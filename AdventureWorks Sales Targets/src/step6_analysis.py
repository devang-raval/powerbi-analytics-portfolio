"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter

from config import CHARTS, INTERIM, PROCESSED, ROOT

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left", "text.parse_math": False})
PCT = PercentFormatter(1, decimals=0)
USD_M = FuncFormatter(lambda x, _: f"${x / 1e6:,.0f}M" if abs(x) >= 1e6 or x == 0 else f"${x / 1e6:,.1f}M")


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return None if pd.isna(x) else round(float(x), 4)


def main():
    f = pd.read_pickle(INTERIM / "labelled.pkl")
    s, p, rs, sp, spr, rg, ry = (f[k] for k in ["sales", "product", "reseller", "salesperson", "sp_region", "region",
                                               "rep_year"])
    comp = f["company_month"]
    S = {"headline": {"sales": r4(s["Sales"].sum()), "cost": r4(s["Cost"].sum()),
                      "gross_margin": r4(s["gross_margin"].sum()),
                      "margin_pct": r4(s["gross_margin"].sum() / s["Sales"].sum()),
                      "orders": int(s["SalesOrderNumber"].nunique()), "lines": int(len(s)),
                      "resellers_buying": int(s["ResellerKey"].nunique()), "first": str(s["OrderDate"].min().date()),
                      "last": str(s["OrderDate"].max().date())},
         "fy_sales": s.groupby("fiscal_year")["Sales"].sum().round(2).to_dict()}
    fy = S["fy_sales"]
    S["fy_growth_2019"] = r4(fy[2019] / fy[2018] - 1)
    S["fy2020_ytd_vs_fy2019_same_months"] = r4(
        s[(s.fiscal_year == 2020)]["Sales"].sum() / s[(s.fiscal_year == 2019) & (s.fiscal_month <= 11)]["Sales"].sum() - 1)

    # monthly sales + forecast
    fc = pd.read_csv(PROCESSED / "fact_sales_forecast.csv", parse_dates=["month_start"])
    sc = pd.read_csv(PROCESSED / "forecast_scores.csv")
    land = pd.read_csv(PROCESSED / "fy_landing.csv")
    S["forecast_scores"] = sc.round(4).to_dict("records")
    S["fy_landing"] = land.round(4).to_dict("records")
    miq = s.groupby("month_in_quarter")["Sales"].sum() / s.groupby("month_in_quarter")["month_start"].nunique()
    S["avg_sales_by_month_in_quarter"] = miq.round(0).to_dict()
    S["mid_quarter_vs_first"] = r4(miq[2] / miq[1])
    sel = sc[sc["selected"]].iloc[0]
    fig, ax = plt.subplots(figsize=(8.5, 3.5))
    ax.bar(comp["month_start"], comp["sales"], width=20,
           color=[BLUE if m == 2 else BLUE_L for m in (comp["month_start"].dt.month - 1) % 3 + 1])
    ax.plot(fc["month_start"], fc["forecast"], color=ORANGE, linewidth=2, marker="o", markersize=3, label="Forecast")
    ax.fill_between(fc["month_start"], fc["low"], fc["high"], color=ORANGE, alpha=0.15, linewidth=0, label="80% range")
    ax.yaxis.set_major_formatter(USD_M)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.grid(axis="x", visible=False)
    l21 = land[land["fiscal_year"] == 2021].iloc[0]
    titled(ax, f"FY2021 should land near ${l21['landing'] / 1e6:.0f}M (80% range ${l21['low'] / 1e6:.0f}-"
               f"{l21['high'] / 1e6:.0f}M)",
           f"Monthly reseller sales; darker bars = middle month of each quarter (avg {miq[2] / miq[1]:.2f}x the "
           f"first month). Trend + quarter model: {sel['wape']:.0%} error over 4 backtests, bias {sel['bias_pct']:+.0%}")
    save(fig, "a1_sales_forecast")

    # FY actual/landing vs target
    tgt = f["targets"]
    comp_t = tgt[tgt["EmployeeKey"] == 277].groupby("fiscal_year")["Target"].sum()
    rep_t = tgt[tgt["EmployeeKey"] != 277].groupby("fiscal_year")["Target"].sum()
    yrs = [2018, 2019, 2020, 2021]
    vals = [fy.get(2018), fy.get(2019), land.loc[land.fiscal_year == 2020, "landing"].iloc[0], l21["landing"]]
    S["company_target_by_fy"] = comp_t.round(0).to_dict()
    S["sum_rep_targets_by_fy"] = rep_t.round(0).to_dict()
    S["attainment_vs_company_target"] = {y: r4(v / comp_t[y]) for y, v in zip(yrs, vals)}
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    x = np.arange(len(yrs))
    ax.bar(x - 0.2, [comp_t[y] for y in yrs], width=0.4, color=GREY, label="Company target (Director of Sales)")
    ax.bar(x + 0.2, vals, width=0.4, color=[BLUE, BLUE, BLUE_L, BLUE_L], label="Actual (lighter = forecast landing)")
    for i, (y, v) in enumerate(zip(yrs, vals)):
        ax.text(i + 0.2, v + 1e6, f"{v / comp_t[y]:.0%}", ha="center", fontsize=8.5, color=INK2)
    ax.set_xticks(x, [f"FY{y}" for y in yrs])
    ax.yaxis.set_major_formatter(USD_M)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.grid(axis="x", visible=False)
    titled(ax, "Sales grow every year, but the target grows faster: FY2021 is on course for about 65%",
           "Company target vs actual sales by fiscal year (Jul-Jun); % = attainment. FY2020 includes a June "
           "forecast; FY2021 is all forecast")
    save(fig, "a2_target_vs_actual")

    # target realism vs attainment
    real = pd.read_csv(PROCESSED / "target_realism.csv")
    S["target_realism"] = real.round(4).to_dict("records")
    r20 = ry[(ry["fiscal_year"] == 2020) & (ry["Title"] == "Sales Representative")].dropna(subset=["target_vs_prev_actual"])
    rho, pv = stats.spearmanr(r20["target_vs_prev_actual"], r20["attainment"])
    S["fy2020_reps"] = r20[["Salesperson", "actual", "target", "attainment", "attainment_tier", "target_vs_prev_actual",
                            "target_realism"]].round(4).to_dict("records")
    S["fy2020_spearman_stretch_vs_attainment"] = {"rho": r4(rho), "p": r4(pv), "reps": int(len(r20))}
    S["fy2020_tier_counts"] = ry[(ry.fiscal_year == 2020) & (ry.Title == "Sales Representative")][
        "attainment_tier"].value_counts().to_dict()
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    cols = {"On or above target": GREEN, "Near target": BLUE, "Below target": ORANGE}
    ax.scatter(r20["target_vs_prev_actual"], r20["attainment"], c=r20["attainment_tier"].map(cols), s=55, zorder=3,
               edgecolor="white")
    for _, r in r20.iterrows():
        dy = {"Garrett": -0.05, "David": 0.04}.get(r["Salesperson"].split()[0], 0)
        ax.text(r["target_vs_prev_actual"] * 1.06, r["attainment"] + dy, r["Salesperson"].split()[0], fontsize=7.5,
                color=INK2, va="center")
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 4, 8, 16], ["0.5x", "1x", "2x", "4x", "8x", "16x"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.axhline(1, color=INK2, linestyle="--", linewidth=1)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("FY2020 target as a multiple of the rep's FY2019 sales")
    ax.set_ylabel("FY2020 attainment (Jul-May)")
    titled(ax, "Attainment mostly measures the target: the bigger the stretch, the lower the score",
           f"Sales reps, FY2020. Spearman rho {rho:.2f}. Across all rep-years, targets don't track last year's "
           f"sales at all (rho {real['spearman_target_vs_prev_actual'].iloc[0]:.2f})")
    save(fig, "a3_target_realism")

    # margin by category
    s2 = s.merge(p[["ProductKey", "Category", "Subcategory", "margin_tier"]], on="ProductKey")
    cat = s2.groupby("Category").agg(sales=("Sales", "sum"), margin=("gross_margin", "sum"),
                                     below=("below_cost", "mean"))
    cat["margin_pct"] = cat["margin"] / cat["sales"]
    cat["share"] = cat["sales"] / cat["sales"].sum()
    S["category"] = cat.round(4).reset_index().to_dict("records")
    sub = s2.groupby("Subcategory").agg(sales=("Sales", "sum"), margin=("gross_margin", "sum"))
    sub["margin_pct"] = sub["margin"] / sub["sales"]
    S["worst_subcategories"] = sub.sort_values("margin").head(6).round(4).reset_index().to_dict("records")
    tiers = p[p["sold"] == 1].groupby(["Category", "margin_tier"]).size().unstack(fill_value=0)
    S["product_margin_tiers"] = tiers.to_dict("index")
    loss_rev = s2.loc[s2["margin_tier"] == "Loss at list price", "Sales"].sum()
    S["revenue_from_loss_at_list_products"] = r4(loss_rev / s2["Sales"].sum())
    bikes = cat.loc["Bikes"]
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    order = cat.sort_values("sales", ascending=True)
    ax.barh(order.index, order["margin_pct"], color=[ORANGE if v < 0 else BLUE for v in order["margin_pct"]],
            height=0.55)
    for i, (c, r) in enumerate(order.iterrows()):
        ax.text(max(r["margin_pct"], 0) + 0.01, i, f"{r['margin_pct']:+.1%} margin on {r['share']:.0%} of sales",
                va="center", fontsize=8.5, color=INK2)
    ax.axvline(0, color=INK2, linewidth=1)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlim(-0.05, 0.6)
    ax.set_xlabel("Gross margin (sales minus standard cost)")
    ax.grid(axis="y", visible=False)
    titled(ax, f"Bikes are {bikes['share']:.0%} of sales and lose money: the whole business makes "
               f"{S['headline']['margin_pct']:.1%}",
           f"{tiers.loc['Bikes', 'Loss at list price']} of {int(tiers.loc['Bikes'].sum())} bikes are priced below "
           f"their standard cost even before any discount ({S['revenue_from_loss_at_list_products']:.0%} of all revenue)")
    save(fig, "a4_margin_by_category")

    # discounts
    disc = s.groupby("discount_band").agg(lines=("Sales", "size"), sales=("Sales", "sum"), below=("below_cost", "mean"),
                                          margin=("gross_margin", "sum"))
    disc["margin_pct"] = disc["margin"] / disc["sales"]
    disc = disc.reindex(["Full price", "Up to 10% off", "10-25% off", "Over 25% off"])
    S["discount_bands"] = disc.round(4).reset_index().to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.0))
    ax.bar(disc.index, disc["below"], color=[BLUE, BLUE, ORANGE, ORANGE], width=0.55)
    for i, (b_, r) in enumerate(disc.iterrows()):
        ax.text(i, r["below"] + 0.02, f"{r['below']:.0%}\n({int(r['lines']):,} lines)", ha="center", fontsize=8.5,
                color=INK2)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1.2)
    ax.set_ylabel("Lines sold below cost")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Discounts finish the job, but {disc.loc['Full price', 'below']:.0%} of full-price lines already "
               "lose money",
           f"Share of sales lines below standard cost, by discount from the product's highest price. "
           f"{disc.loc['Full price', 'lines'] / disc['lines'].sum():.0%} of lines are sold at full price")
    save(fig, "a5_discounts")

    # resellers
    rv = rs[rs["sales"].notna()].sort_values("sales", ascending=False)
    cum = rv["sales"].cumsum() / rv["sales"].sum()
    top20 = cum.iloc[int(len(rv) * 0.2) - 1]
    st = rs.groupby("status").agg(resellers=("ResellerKey", "size"), run_rate=("annual_run_rate", "sum"))
    a_dorm = rs[(rs["abc"] == "A") & (rs["status"].isin(["Dormant", "Overdue"]))]
    S["resellers"] = {"buying": int(len(rv)), "top20_share": r4(top20), "status": st.round(0).reset_index().to_dict("records"),
                      "abc_counts": rs["abc"].value_counts().to_dict(),
                      "a_list_quiet": int(len(a_dorm)), "a_list_quiet_run_rate": r4(a_dorm["annual_run_rate"].sum()),
                      "median_gap_days": r4(rs["median_gap_days"].median()),
                      "never_ordered": int((rs["status"] == "Never ordered").sum())}
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    xr = np.arange(1, len(rv) + 1) / len(rv)
    ax.plot(xr, cum.values, color=INK2, linewidth=1.6, label="Cumulative share of sales")
    quiet = rv["status"].isin(["Dormant", "Overdue"]).values & (rv["abc"] == "A").values
    ax.scatter(xr[quiet], cum.values[quiet], color=ORANGE, s=28, zorder=3, label="Top-tier (A) reseller gone quiet")
    ax.axvline(0.2, color=GREY, linestyle=":", linewidth=1)
    ax.text(0.21, 0.08, f"top 20% = {top20:.0%} of sales", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1.03)
    ax.set_xlabel("Resellers, biggest first")
    ax.set_ylabel("Cumulative share of sales")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    titled(ax, f"{len(a_dorm)} of the top-tier resellers have gone quiet for 6+ months",
           f"Top 20% of resellers bring {top20:.0%} of sales. Status as of 31 May 2020 against each reseller's own "
           f"ordering rhythm (typically every {rs['median_gap_days'].median():.0f} days)")
    save(fig, "a6_resellers")

    # territory mapping vs bookings
    t_out = s.assign(out=1 - s["in_assigned_territory"]).groupby("EmployeeKey").apply(
        lambda t: (t["Sales"] * t["out"]).sum() / t["Sales"].sum(), include_groups=False).rename("outside_share")
    t_out = t_out.to_frame().join(sp.set_index("EmployeeKey")[["Salesperson", "Title"]]).sort_values("outside_share")
    S["territory_outside_share"] = t_out.round(4).reset_index().to_dict("records")
    S["territory_outside_total"] = r4(1 - (s["Sales"] * s["in_assigned_territory"]).sum() / s["Sales"].sum())
    reps_out = t_out[t_out["outside_share"] > 0]
    fig, ax = plt.subplots(figsize=(8.5, 2.6))
    ax.barh(reps_out["Salesperson"], reps_out["outside_share"],
            color=[ORANGE if v > 0.5 else BLUE for v in reps_out["outside_share"]], height=0.6)
    for i, v in enumerate(reps_out["outside_share"]):
        ax.text(v + 0.01, i, f"{v:.0%}", va="center", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("Share of the rep's sales booked outside the regions they're mapped to")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8)
    titled(ax, f"{S['territory_outside_total']:.0%} of revenue sits outside the rep's mapped regions",
           f"The {len(reps_out)} reps who book sales elsewhere (the other {len(t_out) - len(reps_out)} don't). Security by "
           "region would hide that revenue from the reps who sold it, so the model secures by salesperson too")
    save(fig, "a7_territory_mapping")

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
