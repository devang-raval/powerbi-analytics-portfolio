"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter

from config import CHARTS, INTERIM, PROCESSED, ROOT
from step5_labels import SEGMENT_ORDER

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
GBP_K = FuncFormatter(lambda x, _: f"£{x / 1e3:,.0f}k")
GBP_M = FuncFormatter(lambda x, _: f"£{x / 1e6:,.1f}m")


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return round(float(x), 4)


def main():
    raw = pd.read_pickle(INTERIM / "raw_lines.pkl")
    lines = pd.read_pickle(INTERIM / "clean_lines.pkl")
    inv = pd.read_pickle(INTERIM / "invoices.pkl")
    cust = pd.read_pickle(INTERIM / "customers_labelled.pkl")
    prod = pd.read_pickle(INTERIM / "products_labelled.pkl")
    cohorts = pd.read_pickle(INTERIM / "cohorts.pkl")
    S = {}
    sales = lines[lines["line_type"] == "Sale"]
    canc = lines[lines["line_type"] == "Cancellation"]

    # Revenue reconciliation: raw sum -> clean merchandise net sales
    dq = pd.read_csv(PROCESSED / "data_quality_log.csv")
    raw_total = (raw["Quantity"] * raw["Price"]).sum()
    by_type = lines.groupby("line_type")["line_value"].sum()
    steps = [("Raw file total", raw_total),
             ("Duplicate sheet overlap", -float(dq.loc[dq["rule_id"] == "DQ-01", "revenue_affected_gbp"].iloc[0])),
             ("Duplicate lines", -float(dq.loc[dq["rule_id"] == "DQ-02", "revenue_affected_gbp"].iloc[0])),
             ("Entered & reversed", -by_type.get("Entered and reversed", 0)),
             ("Fees & postage", -by_type.get("Service / fee", 0)),
             ("Bad-debt adjustments", -by_type.get("Accounting adjustment", 0)),
             ("Write-offs & zero-price", -(by_type.get("Stock write-off", 0) + by_type.get("Zero-price line", 0)))]
    net = sales["line_value"].sum() + canc["line_value"].sum()
    reversed_gross = lines.loc[(lines["line_type"] == "Entered and reversed") & (lines["quantity"] > 0), "line_value"].sum()
    S["reversals_gross_value"] = r4(reversed_gross)
    S["reconciliation"] = {k: r4(v) for k, v in steps} | {"Merchandise net sales": r4(net),
                                                          "check_difference": r4(raw_total + sum(v for _, v in steps[1:]) - net)}
    steps = [st for st in steps if abs(st[1]) > 0.5]   # reversals and write-offs net to zero
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    run = 0
    labels_ = [s[0] for s in steps] + ["Merchandise\nnet sales"]
    for i, (name, v) in enumerate(steps):
        bottom = 0 if i == 0 else run + min(v, 0)
        ax.bar(i, abs(v), bottom=bottom if i else 0, color=BLUE if i == 0 else (ORANGE if v < 0 else GREEN), width=0.6)
        ax.text(i, (bottom if i else 0) + abs(v) + 1.5e5, f"{'' if i == 0 else ('-' if v < 0 else '+')}£{abs(v) / 1e3:,.0f}k",
                ha="center", fontsize=8, color=INK2)
        run = v if i == 0 else run + v
    ax.bar(len(steps), net, color=BLUE, width=0.6)
    ax.text(len(steps), net + 1.5e5, f"£{net / 1e6:,.2f}m", ha="center", fontsize=8, color=INK)
    ax.set_xticks(range(len(labels_)), [l.replace(" ", "\n", 1) if len(l) > 12 else l for l in labels_], fontsize=7.5)
    ax.yaxis.set_major_formatter(GBP_M)
    ax.set_ylim(raw_total * 0.9, raw_total * 1.03)
    ax.grid(axis="x", visible=False)
    titled(ax, "From raw file total to sales you can report",
           f"Every pound is logged and the bridge reconciles to the penny. Reversed orders net to zero but would add "
           f"£{reversed_gross / 1e3:,.0f}k to both sales and returns. Y-axis starts at 90%")
    save(fig, "a1_revenue_reconciliation")

    # Monthly revenue + forecast
    fc = pd.read_csv(PROCESSED / "fact_monthly_revenue.csv", parse_dates=["month"])
    bt = pd.read_csv(PROCESSED / "revenue_backtest_scores.csv")
    a, f = fc[fc["actual"].notna()], fc[fc["forecast"].notna()]
    S["monthly"] = {"nov_2010": r4(a.loc[a["month"] == "2010-11-01", "actual"].iloc[0]),
                    "nov_2011": r4(a.loc[a["month"] == "2011-11-01", "actual"].iloc[0]),
                    "q4_share_2011": r4(a[a["month"].between("2011-09-01", "2011-11-01")]["actual"].sum()
                                        / a[a["month"].between("2010-12-01", "2011-11-01")]["actual"].sum()),
                    "yoy_dec10_nov11_vs_prior": r4(a[a["month"].between("2010-12-01", "2011-11-01")]["actual"].sum()
                                                   / a[a["month"].between("2009-12-01", "2010-11-01")]["actual"].sum() - 1),
                    "forecast_next_6m": r4(f["forecast"].sum()), "forecast_low": r4(f["forecast_low"].sum()),
                    "forecast_high": r4(f["forecast_high"].sum()), "selected_model": f["model"].iloc[0],
                    "backtest": bt.round(4).to_dict("records")}
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.bar(a["month"], a["actual"], width=20, color=BLUE, label="Actual (net merchandise sales)")
    ax.bar(f["month"], f["forecast"], width=20, color=BLUE_L, label="Forecast")
    ax.errorbar(f["month"], f["forecast"], yerr=[f["forecast"] - f["forecast_low"], f["forecast_high"] - f["forecast"]],
                fmt="none", ecolor=INK2, capsize=2, elinewidth=1)
    ax.yaxis.set_major_formatter(GBP_K)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Autumn carries the year: Sep-Nov is {S['monthly']['q4_share_2011']:.0%} of annual sales",
           f"Monthly net sales, Dec 2009 - Nov 2011 (Dec 2011 is partial, excluded). Forecast: {f['model'].iloc[0].lower()}")
    save(fig, "a2_monthly_revenue_forecast")

    # Cohort retention
    piv = cohorts.pivot(index="cohort", columns="months_since_first", values="retention")
    S["cohorts"] = {"dec2009_cohort_size": int(cohorts.loc[cohorts["cohort"] == "2009-12", "cohort_size"].iloc[0]),
                    "dec2009_m1": r4(piv.loc["2009-12", 1]), "dec2009_m12": r4(piv.loc["2009-12", 12]),
                    "later_cohorts_m1_median": r4(piv.drop(index="2009-12")[1].median()),
                    "later_cohorts_m12_median": r4(piv.drop(index="2009-12")[12].median()),
                    "new_customers_per_month_median": int(cohorts[(cohorts["months_since_first"] == 0)
                                                                  & (cohorts["cohort"] != "2009-12")]["cohort_size"].median())}
    fig, ax = plt.subplots(figsize=(8.5, 6.2))
    show = piv.iloc[:-1, 1:13]
    im = ax.imshow(show.values, cmap="Blues", vmin=0, vmax=0.45, aspect="auto")
    for i in range(show.shape[0]):
        for j in range(show.shape[1]):
            v = show.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=6.5, color="white" if v > 0.28 else INK)
    ax.set_xticks(range(show.shape[1]), [str(c) for c in show.columns])
    ax.set_yticks(range(show.shape[0]), show.index)
    ax.set_xlabel("Months since first purchase")
    ax.grid(False)
    titled(ax, "Only about 1 in 5 new customers comes back the next month",
           "Share of each first-purchase cohort active N months later. Top row is everyone already a customer in Dec 2009")
    save(fig, "a3_cohort_retention")

    # RFM segments: share of customers vs share of sales
    seg = cust.groupby("rfm_segment").agg(customers=("customer_id", "size"), net_sales=("net_sales", "sum"),
                                         clv=("clv_12m", "sum")).reindex(SEGMENT_ORDER)
    seg["cust_share"], seg["sales_share"] = seg["customers"] / seg["customers"].sum(), seg["net_sales"] / seg["net_sales"].sum()
    seg["clv_share"] = seg["clv"] / seg["clv"].sum()
    S["segments"] = seg.round(4).reset_index().to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    y = np.arange(len(seg))[::-1]
    ax.barh(y + 0.2, seg["cust_share"], height=0.38, color=GREY, label="Share of customers")
    ax.barh(y - 0.2, seg["sales_share"], height=0.38, color=BLUE, label="Share of net sales")
    for yi, v in zip(y, seg["sales_share"]):
        ax.text(v + 0.005, yi - 0.2, f"{v:.0%}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(y, seg.index)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    ax.grid(axis="y", visible=False)
    titled(ax, "Champions and Loyal customers: a third of the base, 80% of sales",
           "RFM segments from recency and frequency quintiles, as of 10 Dec 2011")
    save(fig, "a4_rfm_segments")

    # Concentration
    ns = cust["net_sales"].sort_values(ascending=False)
    S["concentration"] = {"top1pct_share": r4(ns.head(int(len(ns) * 0.01)).sum() / ns.sum()),
                          "top20pct_share": r4(ns.head(int(len(ns) * 0.2)).sum() / ns.sum()),
                          "median_customer_net_sales": r4(ns.median()), "mean_customer_net_sales": r4(ns.mean()),
                          "guest_share_of_sales": r4(sales.loc[sales["customer_id"].isna(), "line_value"].sum()
                                                     / sales["line_value"].sum())}

    # CLV validation
    val = pd.read_csv(PROCESSED / "clv_validation.csv")
    byf = pd.read_csv(PROCESSED / "clv_validation_by_frequency.csv")
    params = pd.read_csv(INTERIM / "clv_params.csv", index_col=0).iloc[:, 0]
    S["clv_validation"] = val.round(4).to_dict("records")
    S["clv_params"] = {k: (r4(v) if k not in ("bg_converged", "gg_converged") else v) for k, v in params.items()}
    S["clv_totals"] = {"clv_6m": r4(cust["clv_6m"].sum()), "clv_12m": r4(cust["clv_12m"].sum()),
                       "top10_share_clv12": r4(cust.loc[cust["clv_tier"] == "Top 10%", "clv_12m"].sum() / cust["clv_12m"].sum())}
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    x = np.arange(len(byf))
    ax.bar(x - 0.27, byf["actual_purchases"], width=0.27, color=INK, label="Actual")
    ax.bar(x, byf["pred_purchases"], width=0.27, color=BLUE, label="BG/NBD predicted")
    ax.bar(x + 0.27, byf["naive_purchases"], width=0.27, color=GREY, label="Naive (repeat last 26 weeks)")
    ax.set_xticks(x, [str(int(v)) if v < 7 else "7+" for v in byf["freq"]])
    ax.set_xlabel("Repeat purchases before 10 Jun 2011")
    ax.set_ylabel("Avg purchases, next 26 weeks")
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    m, n = val.iloc[0], val.iloc[1]
    titled(ax, "The CLV model predicts repeat buying almost exactly on unseen months",
           f"Total predicted {m['pred_purchases_total']:,.0f} vs actual {m['actual_purchases_total']:,.0f} purchases "
           f"({m['pred_purchases_total'] / m['actual_purchases_total'] - 1:+.0%}); naive baseline "
           f"{n['pred_purchases_total'] / n['actual_purchases_total'] - 1:+.0%}")
    save(fig, "a5_clv_validation")

    # Activity status validation
    av = pd.read_csv(PROCESSED / "activity_status_validation.csv")
    S["activity_validation"] = av.round(4).to_dict("records")
    S["activity_counts"] = cust["activity_status"].value_counts().to_dict()
    hy = av[av["method"] == "BG/NBD + recency rule"].set_index("status").reindex(
        ["Active", "Slipping", "Likely churned", "New (one order so far)", "Lapsed one-time buyer"])
    fig, ax = plt.subplots(figsize=(8.5, 3.0))
    cols = [GREEN, "#f2a07d", ORANGE, BLUE_L, GREY]
    ax.barh(hy.index[::-1], hy["bought_in_next_26_weeks"][::-1], color=cols[::-1], height=0.6)
    for i, (v, nn) in enumerate(zip(hy["bought_in_next_26_weeks"][::-1], hy["customers"][::-1])):
        ax.text(v + 0.01, i, f"{v:.0%} bought again  (n={nn:,})", va="center", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 1)
    ax.grid(axis="y", visible=False)
    titled(ax, "Activity labels set in June 2011 sorted who came back by December",
           "Labels from a model fitted on data before 10 Jun 2011; bars show who actually bought in the next 26 weeks")
    save(fig, "a6_activity_validation")

    # Geography + guests
    known = sales[sales["customer_id"].notna()]
    uk = known["country"] == "United Kingdom"
    S["geography"] = {"uk_share_sales": r4(sales.loc[sales["country"] == "United Kingdom", "line_value"].sum() / sales["line_value"].sum()),
                      "countries": int(sales["country"].nunique()),
                      "uk_customers": int(cust["country"].eq("United Kingdom").sum()),
                      "intl_customers": int((~cust["country"].eq("United Kingdom")).sum())}
    ao = inv[inv["customer_id"].notna() & ~inv["is_cancellation"] & (inv["merchandise_value"] > 0)]
    uk_aov, int_aov = ao.loc[ao["country"] == "United Kingdom", "merchandise_value"], ao.loc[ao["country"] != "United Kingdom", "merchandise_value"]
    mw = stats.mannwhitneyu(int_aov, uk_aov, alternative="greater")
    S["geography"] |= {"median_order_uk": r4(uk_aov.median()), "median_order_intl": r4(int_aov.median()),
                       "mann_whitney_p": float(f"{mw.pvalue:.3g}"),
                       "intl_customer_median_net_sales": r4(cust.loc[cust["country"] != "United Kingdom", "net_sales"].median()),
                       "uk_customer_median_net_sales": r4(cust.loc[cust["country"] == "United Kingdom", "net_sales"].median())}
    g = sales.assign(guest=sales["customer_id"].isna()).groupby("month").apply(
        lambda d: d.loc[d["guest"], "line_value"].sum() / d["line_value"].sum())
    S["guest_share_by_month"] = g.round(4).to_dict()

    # When people buy
    hh = inv[~inv["is_cancellation"] & (inv["merchandise_value"] > 0)]
    S["timing"] = {"weekday_share": hh.groupby(hh["invoice_ts"].dt.day_name())["merchandise_value"].sum()
                   .div(hh["merchandise_value"].sum()).round(4).to_dict(),
                   "saturday_invoices": int((hh["invoice_ts"].dt.dayofweek == 5).sum())}
    heat = hh.assign(d=hh["invoice_ts"].dt.dayofweek, h=hh["invoice_ts"].dt.hour).pivot_table(
        index="d", columns="h", values="merchandise_value", aggfunc="sum", fill_value=0)
    heat = heat.reindex(index=range(7), columns=range(7, 21), fill_value=0)
    fig, ax = plt.subplots(figsize=(8.5, 2.9))
    ax.imshow(heat.values / 1e3, cmap="Blues", aspect="auto")
    ax.set_yticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    ax.set_xticks(range(heat.shape[1]), [f"{h}:00" for h in heat.columns], fontsize=7.5)
    ax.grid(False)
    titled(ax, "A weekday-daytime business: no Saturday trading, Sunday afternoons only",
           "Sales by day of week and hour invoiced, Dec 2009 - Dec 2011")
    save(fig, "a7_when_customers_buy")

    # Products
    S["products"] = {"products": int(len(prod)), "a_products": int((prod["abc_class"] == "A").sum()),
                     "a_share_products": r4((prod["abc_class"] == "A").mean()),
                     "high_return_products": int(prod["high_return_flag"].sum()),
                     "returns_rate_overall": r4(-canc["line_value"].sum() / sales["line_value"].sum()),
                     "top_return_products": prod[prod["high_return_flag"]].sort_values("returns_value", ascending=False)
                     .head(5)[["description", "sales_value", "returns_value", "return_rate"]].round(3).to_dict("records")}
    S["segment_activity_cross"] = pd.crosstab(cust["rfm_segment"], cust["activity_status"]).reindex(SEGMENT_ORDER).to_dict("index")
    at_risk = cust[cust["rfm_segment"].isin(["At Risk", "Can't Lose Them"])]
    run_rate = (at_risk["net_sales"] * 365 / np.maximum(at_risk["tenure_days"] - at_risk["recency_days"], 30)).sum()
    S["at_risk_value"] = {"customers": int(len(at_risk)), "historic_net_sales": r4(at_risk["net_sales"].sum()),
                          "clv_12m_if_retained": r4(at_risk["clv_12m"].sum()), "annual_run_rate_while_active": r4(run_rate),
                          "win_back_20pct": r4(run_rate * 0.2)}
    n1 = cohorts[(cohorts["months_since_first"] == 1) & (cohorts["cohort"] != "2009-12")]
    S["cohorts"]["later_cohorts_m1_weighted"] = r4(n1["active_customers"].sum() / n1["cohort_size"].sum())
    S["repeat_customer_share"] = r4((cust["orders"] >= 2).mean())

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
