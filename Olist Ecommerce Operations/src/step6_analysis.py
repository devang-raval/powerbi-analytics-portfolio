"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, PercentFormatter

from config import CHARTS, INTERIM, PROCESSED, REGION, ROOT

BLUE, BLUE_L, GREY, INK, INK2, SURFACE = "#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e", "#fcfcfb"
ORANGE = "#eb6834"
REGION_COLORS = {"North": "#2a78d6", "Northeast": "#eb6834", "Center-West": "#1baf7a",
                 "Southeast": "#a3a29c", "South": "#6250d6"}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#ecebe7", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left",
})


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return c - h, c + h


def titled(ax, title, subtitle):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return round(float(x), 4)


def main():
    o = pd.read_csv(INTERIM / "labelled_orders.csv", parse_dates=[
        "order_purchase_timestamp", "order_delivered_customer_date", "purchase_date"], low_memory=False)
    w = o[o["in_analysis_window"]]
    sc = w[w["is_delivery_scored"]]                        # on time, late or overdue
    dlv = sc[sc["order_delivered_customer_date"].notna()]  # actually arrived
    S = {}

    S["headline"] = {
        "orders_in_window": int(len(w)), "delivery_scored": int(len(sc)),
        "late_or_undelivered_rate": r4(sc["is_late"].mean()),
        "late_rate_delivered_only": r4((dlv["delivery_outcome"] == "Late").mean()),
        "overdue_undelivered": int((sc["delivery_outcome"] == "Not delivered (overdue)").sum()),
        "avg_review": r4(w["review_score"].mean()),
        "negative_review_share": r4((w["review_score"].dropna() <= 2).mean()),
        "median_delivery_days": r4(dlv["delivery_days"].median()),
        "median_promised_days": r4(dlv["promised_days"].median()),
        "median_days_early": r4(-dlv["days_vs_promise"].median()),
    }

    # Monthly late rate
    m = sc.assign(month=sc["purchase_date"].dt.to_period("M").dt.to_timestamp())
    monthly = m.groupby("month").agg(orders=("order_id", "size"), late=("is_late", "mean")).reset_index()
    S["monthly_late_rate"] = {d.strftime("%Y-%m"): r4(v) for d, v in zip(monthly["month"], monthly["late"])}
    strike = o[o["mentions_strike"]].assign(month=lambda d: d["purchase_date"].dt.to_period("M").astype(str))
    S["strike_mentions_by_month"] = strike["month"].value_counts().sort_index().to_dict()
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    hi = monthly["late"] > monthly["late"].median() * 2
    ax.bar(monthly["month"].dt.strftime("%b\n%y"), monthly["late"], color=np.where(hi, ORANGE, BLUE), width=0.65)
    ax.yaxis.set_major_locator(MultipleLocator(0.05))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x", visible=False)
    for i, (mo, v) in enumerate(zip(monthly["month"], monthly["late"])):
        if hi.iloc[i]:
            ax.text(i, v + 0.004, f"{v:.0%}", ha="center", fontsize=8.5, color=INK)
    titled(ax, "Lateness isn't steady: it comes in shocks",
           "Share of orders late or never delivered, by purchase month. Orange = more than twice the typical month")
    save(fig, "a1_monthly_late_rate")

    # Review score vs delivery vs promise (dose-response)
    def bucket(r):
        if r["delivery_outcome"] == "Not delivered (overdue)":
            return "Never arrived"
        d = r["days_vs_promise"]
        if d <= -10: return "10+ days early"
        if d <= -1: return "1-9 days early"
        if d == 0: return "On the day"
        if d <= 3: return "1-3 days late"
        if d <= 7: return "4-7 days late"
        if d <= 14: return "8-14 days late"
        return "15+ days late"
    order = ["10+ days early", "1-9 days early", "On the day", "1-3 days late", "4-7 days late",
             "8-14 days late", "15+ days late", "Never arrived"]
    rv = sc[sc["review_score"].notna()].copy()
    rv["bucket"] = rv.apply(bucket, axis=1)
    dose = rv.groupby("bucket").agg(orders=("order_id", "size"), avg_score=("review_score", "mean"),
                                    negative=("review_score", lambda s: (s <= 2).mean())).reindex(order)
    S["review_by_delivery_bucket"] = dose.round(4).reset_index().to_dict("records")
    on, late = rv.loc[~rv["is_late"], "review_score"], rv.loc[rv["is_late"], "review_score"]
    u = stats.mannwhitneyu(on, late, alternative="greater")
    S["review_late_vs_ontime"] = {"avg_on_time": r4(on.mean()), "avg_late": r4(late.mean()),
                                  "neg_on_time": r4((on <= 2).mean()), "neg_late": r4((late <= 2).mean()),
                                  "mann_whitney_p": float(f"{u.pvalue:.3g}"),
                                  "late_share_of_orders": r4(rv["is_late"].mean()),
                                  "late_share_of_negative_reviews": r4(rv.loc[rv["review_score"] <= 2, "is_late"].mean())}
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    cols = [BLUE if "early" in b or b == "On the day" else ORANGE for b in order]
    ax.bar(range(len(order)), dose["avg_score"], color=cols, width=0.65)
    for i, (v, n) in enumerate(zip(dose["avg_score"], dose["orders"])):
        ax.text(i, v + 0.06, f"{v:.1f}", ha="center", fontsize=9, color=INK)
        ax.text(i, 0.12, f"n={n:,}", ha="center", fontsize=6.8, color="white")
    ax.set_xticks(range(len(order)), [b.replace(" days", "d").replace("Never arrived", "Never\narrived") for b in order],
                  fontsize=8.5)
    ax.set_ylim(0, 5.3)
    ax.set_ylabel("Average review (1-5)")
    ax.grid(axis="x", visible=False)
    titled(ax, "Reviews hold up until the promised date, then collapse within a week",
           "Average review score by when the order arrived relative to the promised date")
    save(fig, "a2_review_vs_delivery")

    # Where the time goes
    tt = dlv.dropna(subset=["handling_days", "transit_days"])
    parts = tt.groupby("is_late")[["handling_days", "transit_days"]].median()
    S["time_split_median_days"] = {("late" if k else "on_time"): {c: r4(v) for c, v in r.items()}
                                   for k, r in parts.iterrows()}
    fig, ax = plt.subplots(figsize=(8.5, 2.6))
    labels = ["On-time orders", "Late orders"]
    for i, k in enumerate([False, True]):
        h, t = parts.loc[k, "handling_days"], parts.loc[k, "transit_days"]
        ax.barh(i, h, color=GREY, height=0.55)
        ax.barh(i, t, left=h, color=ORANGE if k else BLUE, height=0.55)
        ax.text(h / 2, i, f"{h:.1f}d", ha="center", va="center", fontsize=8.5, color="white")
        ax.text(h + t / 2, i, f"carrier {t:.1f}d", ha="center", va="center", fontsize=8.5, color="white")
    ax.set_yticks([0, 1], labels)
    ax.set_xlabel("Median days from purchase")
    ax.grid(axis="y", visible=False)
    titled(ax, "Late orders lose their time with the carrier, not the seller",
           "Grey = seller handling (purchase to carrier pickup). Colour = carrier transit (pickup to customer)")
    save(fig, "a3_where_time_goes")

    # Missed shipping limit
    ms = dlv[dlv["handling_days"].notna()]
    t = pd.crosstab(ms["missed_ship_limit"], ms["is_late"])
    S["missed_ship_limit"] = {"share_of_orders": r4(ms["missed_ship_limit"].mean()),
                              "late_rate_missed": r4(ms.loc[ms["missed_ship_limit"], "is_late"].mean()),
                              "late_rate_met": r4(ms.loc[~ms["missed_ship_limit"], "is_late"].mean()),
                              "share_of_late_orders": r4(ms.loc[ms["is_late"], "missed_ship_limit"].mean()),
                              "chi2_p": float(f"{stats.chi2_contingency(t)[1]:.3g}")}

    # Late rate by customer state
    st = sc.groupby("customer_state").agg(n=("order_id", "size"), k=("is_late", "sum")).reset_index()
    st["rate"] = st["k"] / st["n"]
    ci = st.apply(lambda r: wilson(r["k"], r["n"]), axis=1, result_type="expand")
    st["lo"], st["hi"] = ci[0], ci[1]
    st["region"] = st["customer_state"].map(REGION)
    st = st.sort_values("rate")
    S["state_late_rate"] = st.round(4).to_dict("records")
    S["state_chi2_p"] = float(f"{stats.chi2_contingency(pd.crosstab(sc['customer_state'], sc['is_late']))[1]:.3g}")
    reg = sc.groupby("customer_region")["is_late"].agg(["mean", "size"])
    S["region_late_rate"] = {k: {"rate": r4(v["mean"]), "orders": int(v["size"])} for k, v in reg.iterrows()}
    fig, ax = plt.subplots(figsize=(8.5, 7.2))
    ax.barh(st["customer_state"], st["rate"], color=st["region"].map(REGION_COLORS), height=0.65)
    ax.errorbar(st["rate"], st["customer_state"], xerr=[st["rate"] - st["lo"], st["hi"] - st["rate"]],
                fmt="none", ecolor=INK2, elinewidth=0.8, capsize=1.5)
    avg = sc["is_late"].mean()
    ax.axvline(avg, color=INK2, linestyle="--", linewidth=1)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in REGION_COLORS.values()]
    ax.legend(handles, REGION_COLORS.keys(), frameon=False, loc="lower right", fontsize=8.5)
    titled(ax, "The Northeast waits longest, and Rio is the big-volume outlier",
           f"Late or never delivered, by customer state, 95% intervals. Dashed line = average ({avg:.1%})")
    save(fig, "a5_state_late_rate")

    # Promise padding + what-if
    dv = dlv["days_vs_promise"]
    S["promise_padding"] = {"median_days_early": r4(-dv.median()), "share_10plus_early": r4((dv <= -10).mean()),
                            "p25_days_early": r4(-dv.quantile(0.75)), "p75_days_early": r4(-dv.quantile(0.25))}
    whatif = []
    overdue_n = (sc["delivery_outcome"] == "Not delivered (overdue)").sum()
    for k in range(0, 16):
        late_k = ((dv + k) > 0).sum() + overdue_n
        whatif.append({"days_removed_from_promise": k, "late_rate": late_k / len(sc),
                       "avg_promised_days": dlv["promised_days"].median() - k})
    whatif = pd.DataFrame(whatif)
    whatif.to_csv(PROCESSED / "promise_whatif.csv", index=False)
    S["promise_whatif"] = whatif.round(4).to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    clipped = dv.clip(-40, 30)
    ax.hist(clipped[clipped <= 0], bins=range(-40, 1), color=BLUE)
    ax.hist(clipped[clipped > 0], bins=range(1, 31), color=ORANGE)
    ax.axvline(dv.median(), color=INK2, linestyle="--", linewidth=1)
    ax.text(-39, ax.get_ylim()[1] * 0.9, f"median: delivered {-dv.median():.0f} days early\n"
            f"{(dv <= -10).mean():.0%} arrive 10+ days early", ha="left", fontsize=8.5, color=INK2)
    ax.set_xlabel("Days delivered vs promised date (negative = early)")
    ax.set_ylabel("Orders")
    ax.grid(axis="x", visible=False)
    titled(ax, "Delivery promises are padded by almost two weeks",
           "Delivered orders, clipped to -40 / +30 days. Blue = on time or early, orange = late")
    save(fig, "a6_promise_padding")

    # Targeted what-if: the shortest, most common route (SP seller -> SP customer)
    sp = sc[(sc["same_state"] == True) & (sc["customer_state"] == "SP")]
    spd = sp[sp["delivery_outcome"].isin(["On time", "Late"])]
    sp_over = (sp["delivery_outcome"] == "Not delivered (overdue)").sum()
    S["sp_to_sp_route"] = {"orders": int(len(sp)), "share_of_orders": r4(len(sp) / len(sc)),
                           "median_promised_days": r4(sp["promised_days"].median()),
                           "median_delivery_days": r4(sp["delivery_days"].median()),
                           "late_rate_now": r4(sp["is_late"].mean()),
                           "late_rate_if_5_days_tighter": r4((((spd["days_vs_promise"] + 5) > 0).sum() + sp_over) / len(sp)),
                           "p95_delivery_days": r4(spd["delivery_days"].quantile(0.95))}
    top_late = sc.groupby("customer_state")["is_late"].agg(["sum", "mean", "size"]).sort_values("sum", ascending=False)
    S["largest_late_piles"] = [{"state": k, "late_orders": int(v["sum"]), "late_rate": r4(v["mean"]),
                                "orders": int(v["size"])} for k, v in top_late.head(5).iterrows()]

    # What negative reviews are about
    neg = w[(w["review_score"] <= 2) & w["has_comment"].fillna(False).astype(bool)]
    tcols = [c for c in o.columns if c.startswith("topic_") and c != "topic_praised_delivery"]
    shares = neg[tcols].mean().sort_values()
    delivery_any = neg[["topic_not_received", "topic_late_delivery"]].any(axis=1).mean()
    product_any = neg[["topic_wrong_or_missing_item", "topic_damaged_or_defective", "topic_poor_quality"]].any(axis=1).mean()
    S["negative_review_topics"] = {"commented_negative_reviews": int(len(neg)),
                                   "shares": {c.replace("topic_", ""): r4(v) for c, v in shares.items()},
                                   "any_delivery_topic": r4(delivery_any), "any_product_topic": r4(product_any),
                                   "untagged": r4((~neg[tcols].any(axis=1)).mean())}
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    nice = [c.replace("topic_", "").replace("_", " ").capitalize() for c in shares.index]
    colours = [ORANGE if c in ("topic_not_received", "topic_late_delivery") else
               (BLUE if c in ("topic_wrong_or_missing_item", "topic_damaged_or_defective", "topic_poor_quality") else GREY)
               for c in shares.index]
    ax.barh(nice, shares.values, color=colours, height=0.6)
    for i, v in enumerate(shares.values):
        ax.text(v + 0.005, i, f"{v:.0%}", va="center", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", visible=False)
    titled(ax, "Delivery, not the product, is the top reason for a 1-2 star review",
           f"Share of {len(neg):,} commented 1-2 star reviews mentioning each topic (a review can mention several). "
           "Orange = delivery, blue = product")
    save(fig, "a7_negative_review_topics")

    # Category dissatisfaction on ON-TIME orders
    ot = sc[(~sc["is_late"]) & sc["review_score"].notna()]
    cat = ot.groupby("main_category").agg(n=("order_id", "size"), neg=("review_score", lambda s: (s <= 2).mean()))
    cat = cat[cat["n"] >= 1000].sort_values("neg")
    S["category_negative_on_time"] = cat.round(4).reset_index().to_dict("records")
    S["category_chi2_p"] = float(f"{stats.chi2_contingency(pd.crosstab(ot[ot.main_category.isin(cat.index)]['main_category'], ot[ot.main_category.isin(cat.index)]['review_score'] <= 2))[1]:.3g}")
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    base = (ot["review_score"] <= 2).mean()
    ax.barh(cat.index, cat["neg"], color=[ORANGE if v > base * 1.25 else BLUE for v in cat["neg"]], height=0.6)
    ax.axvline(base, color=INK2, linestyle="--", linewidth=1)
    ax.xaxis.set_major_locator(MultipleLocator(0.05))
    for i, (v, n) in enumerate(zip(cat["neg"], cat["n"])):
        ax.text(v + 0.002, i, f"{v:.1%}  (n={n:,})", va="center", fontsize=8, color=INK2)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", visible=False)
    titled(ax, "Even on time, some categories disappoint: a product problem",
           f"1-2 star share among orders delivered on time, categories with 1,000+ orders. Dashed = average ({base:.1%})")
    save(fig, "a8_category_on_time_negative")

    # Does a late first order cost the repeat purchase?
    first = o[o["is_first_order"] & o["is_delivery_scored"]
              & o["order_purchase_timestamp"].between("2017-01-01", "2018-02-28")]
    repeaters = set(o.loc[o["customer_order_seq"] > 1, "customer_unique_id"])
    first = first.assign(repeat=first["customer_unique_id"].isin(repeaters))
    t = pd.crosstab(first["is_late"], first["repeat"])
    S["repeat_after_first_order"] = {"customers": int(len(first)),
                                     "repeat_rate_on_time": r4(first.loc[~first["is_late"], "repeat"].mean()),
                                     "repeat_rate_late": r4(first.loc[first["is_late"], "repeat"].mean()),
                                     "overall_repeat_rate": r4(first["repeat"].mean()),
                                     "chi2_p": float(f"{stats.chi2_contingency(t)[1]:.3g}")}

    # Seller concentration of late orders
    sl = sc.groupby("main_seller_id")["is_late"].agg(["sum", "size"]).sort_values("sum", ascending=False)
    top = int(np.ceil(len(sl) * 0.05))
    S["seller_concentration"] = {"sellers": int(len(sl)), "top5pct_sellers": top,
                                 "top5pct_share_of_late": r4(sl["sum"].head(top).sum() / sl["sum"].sum()),
                                 "top5pct_share_of_orders": r4(sl["size"].head(top).sum() / sl["size"].sum())}

    # Forecast
    fc = pd.read_csv(PROCESSED / "fact_order_forecast.csv", parse_dates=["week_start"])
    a = fc[fc["series"] == "All orders"].set_index("week_start")
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.plot(a.index, a["actual"], color=INK, linewidth=1.8, label="Actual")
    f = a[a["forecast"].notna()]
    last = a["actual"].dropna().index[-1]
    ax.plot([last] + list(f.index), [a.loc[last, "actual"]] + list(f["forecast"]), color=BLUE, linewidth=2,
            label=f"Forecast ({f['model'].iloc[0]})")
    ax.fill_between(f.index, f["forecast_low"], f["forecast_high"], color=BLUE, alpha=0.15, linewidth=0,
                    label="80% range")
    spikes = a[a["is_capped_spike"] == True]
    ax.scatter(spikes.index, spikes["actual"], color=ORANGE, zorder=3, s=25, label="Capped before fitting")
    ax.set_ylabel("Orders per week")
    ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
    titled(ax, f"Weekly orders should hold around {f['forecast'].mean():,.0f} through mid-November",
           "All orders, weeks Mon-Sun. Black Friday 2017 capped so one week doesn't set the trend")
    save(fig, "a9_order_forecast")
    bt = pd.read_csv(PROCESSED / "forecast_backtest_scores.csv")
    S["forecast"] = {"weekly_avg_next_12": r4(f["forecast"].mean()), "total_next_12": r4(f["forecast"].sum()),
                     "low": r4(f["forecast_low"].sum()), "high": r4(f["forecast_high"].sum()),
                     "selected_models": bt[bt["selected"]].round(4).to_dict("records")}

    # Late-risk tiers
    val = pd.read_csv(PROCESSED / "late_risk_validation.csv")
    S["late_risk_tiers"] = val.round(4).to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ax.bar(val["tier"], val["late_rate"], color=[ORANGE, "#f2a07d", GREY], width=0.55)
    for x, (r, n, sh) in enumerate(zip(val["late_rate"], val["orders"], val["share_of_late_orders"])):
        ax.text(x, r + 0.004, f"{r:.1%} late\n{n:,} orders, {sh:.0%} of late ones", ha="center", fontsize=8.5, color=INK2)
    ax.axhline(val["test_base_rate"].iloc[0], color=INK2, linestyle="--", linewidth=1)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylim(0, val["late_rate"].max() * 1.5)
    ax.grid(axis="x", visible=False)
    titled(ax, "High-risk orders run late at over 3x the normal rate",
           f"Out-of-time test on Apr-Aug 2018 orders (model trained on earlier orders). AUC {val['test_auc'].iloc[0]:.2f}")
    save(fig, "a10_late_risk_validation")
    imp = pd.read_csv(PROCESSED / "late_risk_feature_importance.csv").head(6)
    S["late_risk_top_features"] = imp.round(4).to_dict("records")

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
