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

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE = "#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e", "#fcfcfb", "#eb6834"
TYPE_COLORS = {"a": "#2a78d6", "b": "#eb6834", "c": "#1baf7a", "d": "#6250d6"}
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
MILLIONS = FuncFormatter(lambda x, _: f"€{x / 1e6:.0f}m")
THOUSANDS = FuncFormatter(lambda x, _: f"€{x / 1e3:.0f}k")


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
    p = pd.read_pickle(INTERIM / "feat_panel.pkl")
    h, f = p[~p["is_forecast"]], p[p["is_forecast"]]
    o = h[h["is_open_day_valid"]]
    labels = pd.read_csv(INTERIM / "store_labels.csv")
    fc = pd.read_csv(INTERIM / "forecast.csv", parse_dates=["Date"])
    stores = pd.read_csv(INTERIM / "clean_store.csv")
    S = {}

    S["headline"] = {"stores": int(h["Store"].nunique()), "days": int(h["Date"].nunique()),
                     "total_sales": r4(h["Sales"].sum()), "avg_sales_per_open_day": r4(o["Sales"].mean()),
                     "avg_customers_per_open_day": r4(o["Customers"].mean()),
                     "avg_basket": r4(o["Sales"].sum() / o["Customers"].sum()),
                     "forecast_stores": int(f["Store"].nunique()), "forecast_total": r4(fc["forecast"].sum()),
                     "forecast_low": r4(fc["forecast_low"].sum()), "forecast_high": r4(fc["forecast_high"].sum())}

    # Gap stores: the fake dip
    wk = h.assign(week=h["Date"] - pd.to_timedelta(h["DayOfWeek"] - 1, unit="D"))
    wk = wk[(wk["week"] >= "2013-01-07") & (wk["week"] <= "2015-07-20")]
    all_s = wk.groupby("week")["Sales"].sum()
    steady = wk[~wk["is_gap_store"]].groupby("week")["Sales"].sum()
    gap_period = (all_s.index >= "2014-07-01") & (all_s.index <= "2014-12-29")
    S["gap_effect"] = {"gap_stores": int(h.loc[h["is_gap_store"], "Store"].nunique()),
                       "drop_all_stores_h2_2014_vs_h2_2013": r4(all_s[gap_period].sum() /
                                                                all_s[(all_s.index >= "2013-07-01") & (all_s.index <= "2013-12-30")].sum() - 1),
                       "change_steady_stores_same": r4(steady[gap_period].sum() /
                                                       steady[(steady.index >= "2013-07-01") & (steady.index <= "2013-12-30")].sum() - 1)}
    yr = h.groupby(h["Date"].dt.year)["Sales"].sum()
    yr_lfl = h[~h["is_gap_store"]].groupby(h["Date"].dt.year)["Sales"].sum()
    S["gap_effect"]["raw_yoy_2014"] = r4(yr[2014] / yr[2013] - 1)
    S["gap_effect"]["lfl_yoy_2014"] = r4(yr_lfl[2014] / yr_lfl[2013] - 1)
    S["promo_share_of_sales"] = r4(h.loc[h["Promo"] == 1, "Sales"].sum() / h["Sales"].sum())
    S["promo_share_of_open_days"] = r4(o["Promo"].mean())
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    # 4-week rolling sum, because promos run every other week
    ra, rs = all_s.rolling(4).sum(), steady.rolling(4).sum()
    ax.plot(ra.index, ra.values, color=ORANGE, linewidth=2, label="All 1,115 stores, as loaded")
    ax.plot(rs.index, rs.values, color=BLUE, linewidth=2, label="934 stores with complete history")
    ax.axvspan(pd.Timestamp("2014-07-01"), pd.Timestamp("2014-12-31"), color="#f1f0ec", zorder=0)
    ax.text(pd.Timestamp("2014-09-30"), ra.max() * 0.99, "180 stores missing\n(refurbishment)", ha="center",
            fontsize=8.5, color=INK2, va="top")
    ax.yaxis.set_major_formatter(MILLIONS)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    titled(ax, "Summing the raw data invents a 16% slump in late 2014",
           "Sales, rolling 4-week total. The orange dip is 180 stores missing from the file, not lost demand")
    save(fig, "a1_gap_store_artifact")

    # Weekday x promo
    dp = o.groupby(["DayOfWeek", "Promo"])["Sales"].mean().unstack()
    S["weekday_promo"] = {int(k): {"no_promo": r4(v[0]), "promo": r4(v[1]) if not np.isnan(v[1]) else None}
                          for k, v in dp.iterrows()}
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    x = np.arange(7)
    ax.bar(x - 0.2, dp[0], width=0.38, color=GREY, label="No promo")
    ax.bar(x + 0.2, dp[1].fillna(0), width=0.38, color=BLUE, label="Promo")
    ax.set_xticks(x, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun*"])
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=8.5)
    titled(ax, "Promos run Monday to Friday and lift every one of those days",
           "Average sales per open store-day. *Only 33 stores open on Sundays, mostly large Type B stores")
    save(fig, "a2_weekday_promo")

    # Promo lift: customers vs basket
    lab = labels.merge(stores[["Store", "StoreType"]], on="Store")
    S["promo_lift"] = {"median_sales_lift": r4(lab["promo_sales_lift"].median()),
                       "median_customer_lift": r4(lab["promo_customer_lift"].median()),
                       "median_basket_lift": r4(lab["promo_basket_lift"].median()),
                       "p10_sales_lift": r4(lab["promo_sales_lift"].quantile(0.1)),
                       "p90_sales_lift": r4(lab["promo_sales_lift"].quantile(0.9)),
                       "by_store_type": lab.groupby("StoreType")["promo_sales_lift"].median().round(4).to_dict(),
                       "share_of_lift_from_customers": r4(np.log1p(lab["promo_customer_lift"]).median()
                                                          / np.log1p(lab["promo_sales_lift"]).median())}
    rho = stats.spearmanr(lab["promo_sales_lift"], lab["sales_per_day_h1_2015"], nan_policy="omit")
    S["promo_lift_vs_store_size_spearman"] = {"rho": r4(rho.statistic), "p": float(f"{rho.pvalue:.3g}")}
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    for st, g in lab.groupby("StoreType"):
        ax.scatter(g["promo_customer_lift"], g["promo_basket_lift"], s=10, alpha=0.6, color=TYPE_COLORS[st],
                   label=f"Type {st.upper()}", edgecolors="none")
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Promo lift in customers")
    ax.set_ylabel("Promo lift in basket size")
    ax.legend(frameon=False, fontsize=8.5, markerscale=2)
    titled(ax, "Promos work through both more shoppers and bigger baskets",
           f"Each dot is a store. Median sales lift {lab['promo_sales_lift'].median():.0%}: "
           f"customers +{lab['promo_customer_lift'].median():.0%}, basket +{lab['promo_basket_lift'].median():.0%}")
    save(fig, "a3_promo_lift_decomposition")

    # Promo2 - cross-section vs within-store
    d = h[h["is_open_day_valid"] & (h["Promo2"] == 1) & (h["Date"] >= h["promo2_start"]) & (h["month"] != 12)
          & (h["DayOfWeek"] <= 5)].assign(ls=lambda x: np.log(x["Sales"]))
    g = d.groupby(["Store", "promo2_active"])["ls"].mean().unstack().dropna()
    within = np.exp(g[1] - g[0]) - 1
    w_test = stats.wilcoxon(g[1], g[0])
    cross = o.groupby("Promo2")["Sales"].mean()
    S["promo2"] = {"stores_enrolled": int(stores["Promo2"].sum()),
                   "cross_section_gap": r4(cross[1] / cross[0] - 1),
                   "within_store_median_effect": r4(within.median()), "within_store_stores": int(len(within)),
                   "wilcoxon_p": float(f"{w_test.pvalue:.3g}")}

    # Closures and Christmas
    base = o[(o["days_since_closure"] > 30) & (o["days_until_closure"] > 30)]["Sales"].mean()
    reopen = {k: r4(o[o["days_since_closure"] == k]["Sales"].mean() / base) for k in range(1, 8)}
    pre = {k: r4(o[o["days_until_closure"] == k]["Sales"].mean() / base) for k in range(1, 8)}
    S["closure_effect"] = {"after_reopening_index": reopen, "before_closure_index": pre}
    xm = o.assign(dtc=o["days_to_christmas"]).query("-10 <= dtc <= 40")
    xmas = xm.groupby("dtc")["Sales"].mean() / o[o["month"].between(9, 11)]["Sales"].mean()
    S["december_vs_rest"] = r4(o[o["month"] == 12]["Sales"].mean() / o[o["month"] != 12]["Sales"].mean() - 1)
    S["peak_pre_christmas_index"] = r4(xmas[xmas.index > 0].max())
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ks = list(range(1, 8))
    ax.bar([str(k) for k in ks], [reopen[k] - 1 for k in ks], color=BLUE, width=0.6)
    for i, k in enumerate(ks):
        ax.text(i, reopen[k] - 1 + 0.01, f"+{reopen[k] - 1:.0%}", ha="center", fontsize=8.5, color=INK2)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Days since the store reopened after an unusual closure")
    ax.grid(axis="x", visible=False)
    titled(ax, "Reopened stores sell up to 40% more for about a week",
           "Sales vs the same stores' normal days (more than 30 days from any closure)")
    save(fig, "a5_reopening_bounce")

    # Competition: distance (cross-section) vs opening (event)
    summ = pd.read_csv(INTERIM / "competitor_summary.csv", index_col=0).iloc[:, 0]
    placebo = pd.read_csv(PROCESSED / "competitor_placebo.csv")["placebo_sales_change"]
    ev = labels.dropna(subset=["sales_change_vs_chain"])
    mw = stats.mannwhitneyu(ev["sales_change_vs_chain"], placebo, alternative="less")
    spd = o.groupby("Store")["Sales"].mean().to_frame("sales").join(stores.set_index("Store")["CompetitionDistance"])
    sp = stats.spearmanr(spd["sales"], spd["CompetitionDistance"], nan_policy="omit")
    S["competition"] = {"distance_vs_sales_spearman": r4(sp.statistic), "distance_p": float(f"{sp.pvalue:.3g}"),
                        "events": int(summ["events"]), "median_change_events": r4(summ["median_change_events"]),
                        "median_change_placebo": r4(summ["median_change_placebo"]),
                        "placebo_p05": r4(summ["placebo_p05"]), "placebo_p95": r4(summ["placebo_p95"]),
                        "share_events_below_noise": r4(summ["share_events_below_p05"]),
                        "mann_whitney_p": float(f"{mw.pvalue:.3g}"),
                        "lost_10pct_plus": int((labels["competitor_impact"] == "Lost >10%").sum()),
                        "impact_counts": labels["competitor_impact"].value_counts().to_dict()}
    near = ev["competitor_distance_m"] <= ev["competitor_distance_m"].median()
    S["competition"]["median_change_near_half"] = r4(ev.loc[near, "sales_change_vs_chain"].median())
    S["competition"]["median_change_far_half"] = r4(ev.loc[~near, "sales_change_vs_chain"].median())
    S["competition"]["median_distance_events_m"] = r4(ev["competitor_distance_m"].median())
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    bins = np.linspace(-0.4, 0.3, 36)
    ax.hist(placebo.clip(-0.4, 0.3), bins=bins, color=GREY, alpha=0.8, density=True, label="No competitor opened (placebo)")
    ax.hist(ev["sales_change_vs_chain"].clip(-0.4, 0.3), bins=bins, color=ORANGE, alpha=0.75, density=True,
            label=f"Competitor opened nearby ({len(ev)} stores)")
    ax.axvline(0, color=INK2, linewidth=1)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_yticks([])
    ax.set_xlabel("Store sales vs chain, 1-3 months after vs 2 months before")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    titled(ax, "A new competitor costs a typical store about 7% of sales",
           "Event study, compared with the same calculation on stores where nothing happened")
    save(fig, "a6_competitor_event_study")

    # Forecast backtest
    bt = pd.read_csv(PROCESSED / "forecast_backtest_scores.csv")
    S["backtest"] = bt.round(4).to_dict("records")
    det = pd.read_csv(INTERIM / "backtest_detail.csv", parse_dates=["Date"])
    ex = det[det["Store"].isin([1, 262, 769])]
    fig, axes = plt.subplots(3, 1, figsize=(8.5, 6.2), sharex=True)
    for ax, (sid, g) in zip(axes, ex.groupby("Store")):
        g = g.sort_values("Date")
        ax.plot(g["Date"], g["actual"], color=INK, linewidth=1.6, label="Actual")
        ax.plot(g["Date"], g["forecast"], color=BLUE, linewidth=1.6, label="Model")
        ax.plot(g["Date"], g["baseline"], color=GREY, linewidth=1.2, linestyle="--", label="Baseline")
        st = stores.set_index("Store").loc[sid, "StoreType"].upper()
        err = np.abs(g["actual"] - g["forecast"]).sum() / g["actual"].sum()
        ax.text(0.01, 0.9, f"Store {sid} (Type {st}), model error {err:.0%}", transform=ax.transAxes, fontsize=8.5, color=INK2)
        ax.yaxis.set_major_formatter(THOUSANDS)
    axes[0].legend(frameon=False, fontsize=8, ncol=3, loc="upper right")
    m = bt.iloc[0]
    axes[0].set_title("Both follow the promo rhythm; the model is closer on most days", loc="left", pad=22)
    axes[0].text(0, 1.04, f"Backtest on the last 6 weeks of history (20 Jun - 31 Jul 2015). All stores: RMSPE "
                          f"{m['rmspe']:.1%} vs {bt.iloc[1]['rmspe']:.1%} for the best baseline",
                 transform=axes[0].transAxes, fontsize=9, color=INK2)
    save(fig, "a7_backtest_examples")

    # Forecast total
    fs = sorted(set(f["Store"]))
    hist_w = h[h["Store"].isin(fs) & ~h["is_gap_store"]]
    hw = hist_w.assign(week=hist_w["Date"] - pd.to_timedelta(hist_w["DayOfWeek"] - 1, unit="D")).groupby("week")["Sales"].sum()
    nongap_fc = fc[~fc["Store"].isin(set(h.loc[h["is_gap_store"], "Store"]))]
    fw = nongap_fc.assign(week=nongap_fc["Date"] - pd.to_timedelta(nongap_fc["Date"].dt.dayofweek, unit="D")).groupby("week")[
        ["forecast", "forecast_low", "forecast_high"]].sum()
    fw = fw[(fw.index >= "2015-08-03") & (fw.index <= "2015-09-07")]
    hw = hw[(hw.index >= "2014-06-02") & (hw.index <= "2015-07-27")]
    ly = hw[(hw.index >= "2014-08-04") & (hw.index <= "2014-09-08")]
    S["forecast_vs_last_year"] = {"forecast_weeks_sum": r4(fw["forecast"].sum()), "same_weeks_2014": r4(ly.sum()),
                                  "change": r4(fw["forecast"].sum() / ly.sum() - 1),
                                  "stores_compared": int(hist_w["Store"].nunique())}
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.plot(hw.index, hw.values, color=INK, linewidth=1.6, label="Actual")
    ax.plot(fw.index, fw["forecast"], color=BLUE, linewidth=2, label="Forecast")
    ax.fill_between(fw.index, fw["forecast_low"], fw["forecast_high"], color=BLUE, alpha=0.15, linewidth=0, label="80% range")
    ax.yaxis.set_major_formatter(MILLIONS)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    titled(ax, f"Aug-Sep 2015 tracks {S['forecast_vs_last_year']['change']:+.0%} vs the same weeks of 2014",
           f"Weekly sales, the {hist_w['Store'].nunique()} forecast stores with complete history, full weeks only")
    save(fig, "a8_forecast")

    # Growth tiers
    S["growth"] = {"median_yoy": r4(labels["yoy_growth_h1"].median()),
                   "tiers": labels["growth_tier"].value_counts().to_dict(),
                   "by_store_type": lab.groupby("StoreType")["yoy_growth_h1"].median().round(4).to_dict()}
    S["store_type"] = (o.groupby("StoreType")
                       .agg(stores=("Store", "nunique"), sales_per_day=("Sales", "mean"),
                            customers_per_day=("Customers", "mean")).round(2).reset_index().to_dict("records"))
    S["forecast_reliability"] = labels["forecast_reliability"].value_counts().to_dict()
    S["feature_importance_top"] = pd.read_csv(PROCESSED / "forecast_feature_importance.csv").head(8).round(4).to_dict("records")

    # Promo planner and competitor exposure (mirrors the DAX measures)
    lfl_st = set(stores.loc[~stores["Store"].isin(set(h.loc[h["is_gap_store"], "Store"])), "Store"])
    wk_np = o[(o["DayOfWeek"] <= 5) & (o["Promo"] == 0) & o["Date"].between("2015-05-01", "2015-07-31")]
    base = wk_np.groupby("Store")["Sales"].mean()
    li = labels.set_index("Store")
    plan = base * li["promo_sales_lift"].reindex(base.index) * 5
    S["promo_planner_5_days"] = {"extra_sales": r4(plan.sum()),
                                 "high_responder_share": r4(plan[li["promo_responder"].reindex(plan.index) == "High"].sum() / plan.sum())}
    hurt = li[li["competitor_impact"].isin(["Lost >10%", "Lost (beyond normal noise)"])]
    S["competitor_annual_sales_at_risk"] = r4((hurt["sales_per_day_h1_2015"] * -hurt["sales_change_vs_chain"] * 300).sum())
    S["competitor_hurt_stores"] = int(len(hurt))
    lfl = h[h["Store"].isin(lfl_st)]
    S["lfl_jan_jul_2015_vs_2014"] = r4(lfl[lfl["Date"].between("2015-01-01", "2015-07-31")]["Sales"].sum()
                                      / lfl[lfl["Date"].between("2014-01-01", "2014-07-31")]["Sales"].sum() - 1)
    fcl = fc[fc["Store"].isin(lfl_st)]["forecast"].sum()
    ly = h[h["Store"].isin(lfl_st & set(fc["Store"])) & h["Date"].between("2014-08-01", "2014-09-17")]["Sales"].sum()
    S["forecast_vs_same_days_ly_lfl"] = r4(fcl / ly - 1)

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
