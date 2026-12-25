"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter

from config import CHARTS, INTERIM, PROCESSED, ROOT, TENURE_BANDS

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
CONTRACT_COLORS = {"Month-to-month": ORANGE, "One year": BLUE, "Two year": GREEN}
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
USD_K = FuncFormatter(lambda x, _: f"${x / 1e3:,.0f}k")


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return round(float(x), 4)


def rate(df, by):
    t = df.groupby(by)["churned"].agg(customers="size", churned="sum", churn_rate="mean")
    return t.round(4).reset_index().to_dict("records")


def chi2(df, by):
    return float(f"{stats.chi2_contingency(pd.crosstab(df[by], df['churned']))[1]:.3g}")


def main():
    d = pd.read_csv(INTERIM / "labelled_customers.csv")
    act = d[d["churned"] == 0]
    S = {}
    S["headline"] = {"customers": int(len(d)), "churned": int(d["churned"].sum()), "churn_rate": r4(d["churned"].mean()),
                     "mrr_all": r4(d["MonthlyCharges"].sum()), "mrr_churned": r4(d.loc[d.churned == 1, "MonthlyCharges"].sum()),
                     "mrr_churned_share": r4(d.loc[d.churned == 1, "MonthlyCharges"].sum() / d["MonthlyCharges"].sum()),
                     "active_customers": int(len(act)), "active_mrr": r4(act["MonthlyCharges"].sum()),
                     "avg_charge_churned": r4(d.loc[d.churned == 1, "MonthlyCharges"].mean()),
                     "avg_charge_stayed": r4(act["MonthlyCharges"].mean())}
    for col in ["Contract", "InternetService", "PaymentMethod", "tenure_band", "SeniorCitizen", "PaperlessBilling",
                "n_addons", "Partner", "Dependents", "gender"]:
        S[f"churn_by_{col}"] = rate(d, col)
        S[f"chi2_p_{col}"] = chi2(d, col)

    # Contract x tenure
    order = [b[2] for b in TENURE_BANDS]
    piv = d.pivot_table(index="tenure_band", columns="Contract", values="churned", aggfunc="mean").reindex(order)
    cnt = d.pivot_table(index="tenure_band", columns="Contract", values="churned", aggfunc="size").reindex(order)
    S["contract_tenure_matrix"] = {b: {c: r4(v) for c, v in row.items() if not np.isnan(v)} for b, row in piv.iterrows()}
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    x = np.arange(len(order))
    for i, c in enumerate(["Month-to-month", "One year", "Two year"]):
        vals = piv[c].where(cnt[c] >= 30)
        ax.bar(x + (i - 1) * 0.27, vals, width=0.27, color=CONTRACT_COLORS[c], label=c)
    ax.set_xticks(x, order)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    titled(ax, "Month-to-month customers in their first 6 months leave over half the time",
           "Churn rate by tenure and contract (cells with fewer than 30 customers hidden)")
    save(fig, "a1_contract_tenure")

    # Survival curves
    sv = pd.read_csv(PROCESSED / "fact_survival_curve.csv")
    val = pd.read_csv(PROCESSED / "survival_validation.csv")
    S["survival"] = {c: {"m12": r4(g.loc[g.tenure_month == 12, "survival"].iloc[0]),
                         "m24": r4(g.loc[g.tenure_month == 24, "survival"].iloc[0]),
                         "m72": r4(g.loc[g.tenure_month == 72, "survival"].iloc[0]),
                         "month1_hazard": r4(g.loc[g.tenure_month == 1, "hazard"].iloc[0])}
                     for c, g in sv.groupby("contract")}
    S["survival_validation"] = val.round(4).to_dict("records")
    m2m = sv[sv.contract == "Month-to-month"]
    first_year_loss = 1 - m2m.loc[m2m.tenure_month == 12, "survival"].iloc[0]
    S["m2m_share_of_first_year_loss_in_month1"] = r4(m2m.loc[m2m.tenure_month == 1, "hazard"].iloc[0] / first_year_loss)
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    for c, g in sv.groupby("contract"):
        ax.step(g["tenure_month"], g["survival"], where="post", color=CONTRACT_COLORS[c], linewidth=2, label=c)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Months as a customer")
    ax.set_ylabel("Still a customer")
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    a = val[val.contract == "All"].iloc[0]
    half = m2m[m2m["survival"] <= 0.5]["tenure_month"].min()
    titled(ax, f"Half of month-to-month customers are gone by month {half}",
           f"Kaplan-Meier survival by contract. Holdout check: {a['expected_churners']:.0f} churners predicted vs "
           f"{a['actual_churners']} actual ({a['error_pct']:+.0%})")
    save(fig, "a2_survival_curves")
    half = m2m[m2m["survival"] <= 0.5]["tenure_month"].min()
    S["m2m_median_lifetime_months"] = int(half)

    # Adjusted odds ratios
    orr = pd.read_csv(PROCESSED / "churn_odds_ratios.csv")
    S["odds_ratios"] = orr.round(4).to_dict("records")
    nice = {"Contract_Two year": "Two-year contract", "InternetService_No": "No internet service",
            "Contract_One year": "One-year contract", "tenure_years": "Each extra year of tenure",
            "OnlineSecurity_flag": "Online security add-on", "TechSupport_flag": "Tech support add-on",
            "Dependents_Yes": "Has dependents", "monthly_charges_per_10": "Each +$10 monthly charge",
            "PaymentMethod_Credit card (automatic)": "Pays by credit card (auto)",
            "OnlineBackup_flag": "Online backup add-on", "PaymentMethod_Mailed check": "Pays by mailed check",
            "DeviceProtection_flag": "Device protection add-on", "SeniorCitizen_Yes": "Senior citizen",
            "PaymentMethod_Electronic check": "Pays by electronic check", "PaperlessBilling_Yes": "Paperless billing",
            "n_streaming": "Each streaming service", "InternetService_Fiber optic": "Fiber optic internet"}
    o = orr.assign(label=orr["feature"].map(nice))
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    y = np.arange(len(o))
    sig = o["p_value"] < 0.05
    cols = np.where(~sig, GREY, np.where(o["odds_ratio"] > 1, ORANGE, BLUE))
    ax.errorbar(o["odds_ratio"], y, xerr=[o["odds_ratio"] - o["ci_low"], o["ci_high"] - o["odds_ratio"]],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
    ax.scatter(o["odds_ratio"], y, color=cols, s=45, zorder=3)
    ax.axvline(1, color=INK2, linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xticks([0.25, 0.5, 1, 2, 4], ["0.25x", "0.5x", "1x", "2x", "4x"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks(y, o["label"])
    ax.grid(axis="y", visible=False)
    titled(ax, "Contracts, tenure and two add-ons protect; fiber, streaming and e-checks push churn up",
           "Odds of churning, each factor holding the others constant (logistic regression, 95% CI). Grey = not significant")
    save(fig, "a3_odds_ratios")

    # Fiber paradox: is it price?
    inet = d[d["InternetService"] != "No"]
    fp = inet.groupby(["InternetService", "charge_band"])["churned"].agg(["mean", "size"]).reset_index()
    S["fiber_by_charge_band"] = fp.round(4).to_dict("records")
    S["fiber_vs_dsl"] = {"fiber_churn": r4(d.loc[d.is_fiber == 1, "churned"].mean()),
                         "dsl_churn": r4(d.loc[d.InternetService == "DSL", "churned"].mean()),
                         "fiber_avg_charge": r4(d.loc[d.is_fiber == 1, "MonthlyCharges"].mean()),
                         "dsl_avg_charge": r4(d.loc[d.InternetService == "DSL", "MonthlyCharges"].mean()),
                         "fiber_share_of_churners": r4(d.loc[d.churned == 1, "is_fiber"].mean()),
                         "fiber_mrr_share_churned": r4(d.loc[(d.churned == 1) & (d.is_fiber == 1), "MonthlyCharges"].sum()
                                                       / d.loc[d.churned == 1, "MonthlyCharges"].sum())}
    # same price, different technology: fiber vs DSL in the $70-90 band
    band = inet[inet["charge_band"] == "$70-90"]
    S["fiber_vs_dsl_same_price_band"] = {"band": "$70-90", **{k: r4(v) for k, v in band.groupby("InternetService")["churned"].mean().items()},
                                         "chi2_p": chi2(band, "InternetService")}

    # Add-ons
    ad = inet.groupby("n_addons")["churned"].agg(["mean", "size"])
    S["addons_internet_customers"] = {int(k): {"churn": r4(v["mean"]), "customers": int(v["size"])} for k, v in ad.iterrows()}
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ax.bar(ad.index.astype(str), ad["mean"], color=[ORANGE] + [BLUE] * (len(ad) - 1), width=0.6)
    for i, (v, n) in enumerate(zip(ad["mean"], ad["size"])):
        ax.text(i, v + 0.01, f"{v:.0%}\n(n={n:,})", ha="center", fontsize=8.5, color=INK2)
    ax.set_xlabel("Protective add-ons held (security, backup, device protection, tech support)")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylim(0, ad["mean"].max() * 1.3)
    ax.grid(axis="x", visible=False)
    titled(ax, "Each protective add-on makes an internet customer stickier",
           "Churn rate of internet customers by number of protective add-ons")
    save(fig, "a4_addons")

    # Model: gains + tiers
    sc = pd.read_csv(PROCESSED / "churn_model_scores.csv")
    gains = pd.read_csv(PROCESSED / "churn_gains_curve.csv")
    tiers = pd.read_csv(PROCESSED / "risk_tier_validation.csv")
    S["model_scores"] = sc.round(4).to_dict("records")
    S["risk_tiers_oof"] = tiers.round(4).to_dict("records")
    sel = sc[sc["selected"]].iloc[0]
    g = gains[gains["model"] == sel["model"]]
    at30 = g.iloc[(g["share_contacted"] - 0.3).abs().argmin()]["share_of_churners_caught"]
    S["gains_at_30pct"] = r4(at30)
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.plot(g["share_contacted"], g["share_of_churners_caught"], color=BLUE, linewidth=2, label=sel["model"])
    ax.plot([0, 1], [0, 1], color=GREY, linestyle="--", linewidth=1, label="Random")
    ax.scatter([0.3], [at30], color=ORANGE, zorder=3)
    ax.text(0.32, at30 - 0.06, f"Call the riskiest 30% -> reach {at30:.0%} of churners", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Share of customers contacted (highest risk first)")
    ax.set_ylabel("Share of churners reached")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    titled(ax, "The churn score finds 2 of every 3 leavers in the riskiest 30%",
           f"Cumulative gains on a 25% holdout. AUC {sel['auc']:.2f}, top-decile lift {sel['top_decile_lift']:.1f}x")
    save(fig, "a5_gains_curve")

    # MRR forecast + action quadrant
    fc = pd.read_csv(PROCESSED / "fact_mrr_forecast.csv")
    S["mrr_forecast"] = {"today": r4(act["MonthlyCharges"].sum()), "month12": r4(fc["expected_mrr"].iloc[-1]),
                         "month12_low": r4(fc["mrr_low"].iloc[-1]), "month12_high": r4(fc["mrr_high"].iloc[-1]),
                         "retained_pct_m12": r4(fc["mrr_retained_pct"].iloc[-1]),
                         "revenue_12m": r4(fc["expected_mrr"].sum()), "revenue_12m_low": r4(fc["mrr_low"].sum()),
                         "revenue_12m_high": r4(fc["mrr_high"].sum())}
    byc = pd.read_csv(PROCESSED / "fact_mrr_forecast_by_contract.csv")
    start_c = act.groupby("Contract")["MonthlyCharges"].sum()
    end_c = byc[byc.month == 12].set_index("contract")["expected_mrr"]
    S["mrr_loss_by_contract"] = {c: {"today": r4(start_c[c]), "month12": r4(end_c[c]), "loss": r4(start_c[c] - end_c[c]),
                                     "share_of_loss": r4((start_c[c] - end_c[c]) / (start_c - end_c).sum())}
                                 for c in start_c.index}
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    months = np.concatenate([[0], fc["month"]])
    ax.plot(months, np.concatenate([[act["MonthlyCharges"].sum()], fc["expected_mrr"]]), color=BLUE, linewidth=2,
            label="Expected MRR")
    ax.fill_between(fc["month"], fc["mrr_low"], fc["mrr_high"], color=BLUE, alpha=0.2, linewidth=0, label="80% range")
    ax.yaxis.set_major_formatter(USD_K)
    ax.set_xlabel("Months from now")
    ax.set_xticks(range(0, 13, 2))
    ax.legend(frameon=False, fontsize=8.5)
    m2m_share = S["mrr_loss_by_contract"]["Month-to-month"]["share_of_loss"]
    titled(ax, f"Today's customers will pay {1 - fc['mrr_retained_pct'].iloc[-1]:.0%} less a year from now",
           f"Expected monthly recurring revenue from today's {len(act):,} active customers, no new sales. "
           f"{m2m_share:.0%} of the drop is month-to-month")
    save(fig, "a6_mrr_forecast")

    quad = act.groupby("action").agg(customers=("customerID", "size"), mrr=("MonthlyCharges", "sum"),
                                     exp_revenue_12m=("exp_revenue_12m", "sum"), avg_score=("churn_score", "mean"))
    S["action_quadrant"] = quad.round(2).reset_index().to_dict("records")
    scen = pd.read_csv(PROCESSED / "retention_scenario.csv").iloc[0]
    S["retention_scenario"] = {k: r4(v) for k, v in scen.items()}

    # Retention lever summary: churn among active-like profiles
    S["echeck_m2m"] = r4(d[(d.e_check == 1) & (d.is_month_to_month == 1)]["churned"].mean())
    S["new_m2m_0_6"] = r4(d[(d.is_month_to_month == 1) & (d.tenure_band == "0-6 months")]["churned"].mean())
    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
