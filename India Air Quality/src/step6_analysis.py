"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.ticker import PercentFormatter

from config import (BASE_YEARS, CHARTS, FOCUS_CITY, INTERIM, LEVEL_SHIFTS, LOCK_WINDOW, PRE_WINDOW,
                    PROCESSED, ROOT)

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
# colours for the comparison cities
CITY_COLORS = {"Delhi": "#0b0b0b", "Lucknow": "#7a4fb5", "Ahmedabad": ORANGE, "Mumbai": BLUE,
               "Bengaluru": GREEN, "Chennai": GREY}
BUCKET_COLORS = ["#1baf7a", "#9fd36b", "#f2d04b", "#eb6834", "#c0392b", "#6d1b1b"]
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
PCT = PercentFormatter(1, decimals=0)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return None if pd.isna(x) else round(float(x), 4)


def window(df, year, win):
    a, b = (pd.Timestamp(f"{year}-{w}") for w in win)
    return df[(df["Date"] >= a) & (df["Date"] <= b)]


def main():
    d = pd.read_pickle(INTERIM / "labelled_daily.pkl")
    v = d.dropna(subset=["aqi"])
    S = {"headline": {"cities": int(d["City"].nunique()), "city_days": int(len(d)), "valid_aqi_days": int(len(v)),
                      "valid_share": r4(len(v) / len(d)), "date_min": str(d["Date"].min().date()),
                      "date_max": str(d["Date"].max().date())}}
    pub = d.dropna(subset=["aqi_uncapped", "aqi_published"])
    pub = pub[pub["City"] != FOCUS_CITY]
    S["method_check"] = {"median_abs_diff_vs_published": r4((pub["aqi_uncapped"] - pub["aqi_published"]).abs().median()),
                         "corr_vs_published": r4(pub[["aqi_uncapped", "aqi_published"]].corr().iloc[0, 1])}
    S["dominant_pollutant_share"] = v["dominant_pollutant"].value_counts(normalize=True).round(4).to_dict()

    # Ahmedabad correction
    both = d.dropna(subset=["aqi", "aqi_published"])
    rank = both.groupby("City").agg(published=("aqi_published", lambda s: (s > 200).mean()),
                                    corrected=("aqi", lambda s: (s > 200).mean()), days=("aqi", "size"))
    rank = rank[rank["days"] >= 365]
    rank["rank_published"] = rank["published"].rank(ascending=False).astype(int)
    rank["rank_corrected"] = rank["corrected"].rank(ascending=False).astype(int)
    a = d[d["City"] == FOCUS_CITY].dropna(subset=["aqi"])
    S["ahmedabad_fix"] = {"poor_share_published": r4(rank.loc[FOCUS_CITY, "published"]),
                          "poor_share_corrected": r4(rank.loc[FOCUS_CITY, "corrected"]),
                          "poor_share_if_co_kept": r4((a["aqi_if_co_kept"] > 200).mean()),
                          "rank_published": int(rank.loc[FOCUS_CITY, "rank_published"]),
                          "rank_corrected": int(rank.loc[FOCUS_CITY, "rank_corrected"]),
                          "cities_ranked": int(len(rank)),
                          "median_aqi_published": r4(a["aqi_published"].median()),
                          "median_aqi_corrected": r4(a["aqi"].median()),
                          "dominant_after_fix": a["dominant_pollutant"].value_counts(normalize=True).round(4).to_dict(),
                          "co_set_aqi_share_if_kept": r4((a["aqi_if_co_kept"] > a["aqi"]).mean())}
    S["poor_share_ranking"] = rank.sort_values("corrected", ascending=False).round(4).reset_index().to_dict("records")
    top = rank.sort_values("published", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    y = np.arange(len(top))
    ax.barh(y + 0.2, top["published"], height=0.38, color=GREY, label="As published")
    ax.barh(y - 0.2, top["corrected"], height=0.38,
            color=[ORANGE if c == FOCUS_CITY else BLUE for c in top.index], label="Recomputed (CPCB method, CO fixed)")
    ax.set_yticks(y, top.index)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Share of days rated 'Poor' or worse (AQI above 200)")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    f = S["ahmedabad_fix"]
    titled(ax, f"Fixing one copied column moves Ahmedabad from #{f['rank_published']} to #{f['rank_corrected']}",
           f"Its 'Poor or worse' days fall from {f['poor_share_published']:.0%} to {f['poor_share_corrected']:.0%}. "
           f"Cities with a year or more of data, top 10 as published")
    save(fig, "a1_ahmedabad_fix")

    # seasons
    base = d[d["year"].isin(BASE_YEARS)]
    mon = base.groupby(["City", "month"])["PM2.5"].median().unstack()
    S["monthly_pm25_2018_19"] = mon.loc[[c for c in CITY_COLORS if c in mon.index]].round(1).to_dict("index")
    seas = base.groupby(["City", "season"])["PM2.5"].median().unstack()
    S["season_ratio_winter_monsoon"] = (seas["Winter"] / seas["Monsoon"]).round(2).dropna().sort_values().to_dict()
    delhi_ratio = S["season_ratio_winter_monsoon"]["Delhi"]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    for c, col in CITY_COLORS.items():
        lw = 2.6 if c == FOCUS_CITY else 1.6
        ax.plot(range(1, 13), mon.loc[c], color=col, linewidth=lw, marker="o", markersize=3)
        nudge = {"Mumbai": -4, "Ahmedabad": 7, "Chennai": -1, "Bengaluru": -7}.get(c, 0)
        ax.text(12.15, mon.loc[c, 12] + nudge, c, fontsize=8.5, color=INK2, va="center")
    ax.axhline(60, color=INK2, linestyle=":", linewidth=1)
    ax.text(7.1, 63, "National 24-hour standard (60)", fontsize=8, color=INK2)
    ax.set_xticks(range(1, 13), MONTHS)
    ax.set_xlim(0.7, 13.3)
    ax.set_ylabel("Median PM2.5 (ug/m3)")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Delhi's winter air carries {delhi_ratio:.1f}x the PM2.5 of its monsoon air",
           "Median daily PM2.5 by month, 2018-2019. Same cycle everywhere: worst in winter, cleanest in the "
           "monsoon. The north starts from a higher base")
    save(fig, "a2_seasons")

    # Ahmedabad month x year heatmap
    hm = a.groupby(["year", "month"])["aqi"].median().unstack().reindex(index=range(2015, 2021), columns=range(1, 13))
    cnt = d[d["City"] == FOCUS_CITY].groupby(["year", "month"])["aqi"].count().unstack().reindex(
        index=range(2015, 2021), columns=range(1, 13))
    hm = hm.where(cnt >= 15)
    S["ahmedabad_month_year_median_aqi"] = {int(k): {int(m): r4(x) for m, x in r.items()} for k, r in hm.iterrows()}
    yr = a.groupby("year").agg(median_aqi=("aqi", "median"), valid=("aqi", "size"), pm25=("PM2.5", "mean"))
    S["ahmedabad_by_year"] = yr.round(2).reset_index().to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.0))
    cmap = ListedColormap(BUCKET_COLORS)
    norm = BoundaryNorm([0, 50, 100, 200, 300, 400, 500], cmap.N)
    ax.imshow(hm.values, cmap=cmap, norm=norm, aspect="auto")
    for (i, j), val in np.ndenumerate(hm.values):
        ax.text(j, i, "" if np.isnan(val) else f"{val:.0f}", ha="center", va="center", fontsize=8,
                color="white" if (not np.isnan(val) and val > 200) else INK)
        if np.isnan(val):
            ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, color="#ecebe7"))
            ax.text(j, i, "-", ha="center", va="center", fontsize=8, color=GREY)
    ax.set_xticks(range(12), MONTHS)
    ax.set_yticks(range(6), range(2015, 2021))
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in BUCKET_COLORS]
    ax.legend(handles, ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"], frameon=False,
              fontsize=8, ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    titled(ax, "Ahmedabad: 'Poor' winters, clean monsoons, and two years with no usable data",
           "Median AQI by month (recomputed). Grey = fewer than 15 valid days that month (2016-17 PM2.5 monitor gap)")
    save(fig, "a3_ahmedabad_calendar")

    # lockdown (difference-in-differences against 2018-2019)
    pols = ["NO2", "CO", "PM10", "PM2.5", "SO2", "O3"]
    rows = []
    skip = {(c, p) for c, ps, _ in LEVEL_SHIFTS for p in ps}
    for c, g in d.groupby("City"):
        for p in pols:
            if (c, p) in skip:
                continue
            vals = {}
            for yv in BASE_YEARS + [2020]:
                pre, lk = window(g, yv, PRE_WINDOW), window(g, yv, LOCK_WINDOW)
                if pre[p].notna().mean() >= 0.5 and lk[p].notna().mean() >= 0.5:
                    vals[yv] = (pre[p].median(), lk[p].median())
            if 2020 in vals and all(yv in vals for yv in BASE_YEARS):
                did = (np.log(vals[2020][1] / vals[2020][0])
                       - np.mean([np.log(vals[yv][1] / vals[yv][0]) for yv in BASE_YEARS]))
                raw = vals[2020][1] / np.mean([vals[yv][1] for yv in BASE_YEARS]) - 1
                rows.append({"City": c, "pollutant": p, "lockdown_effect": np.exp(did) - 1, "raw_change": raw,
                             "lockdown_2020": vals[2020][1], "lockdown_baseline": np.mean([vals[yv][1] for yv in BASE_YEARS])})
    lk = pd.DataFrame(rows)
    summ = lk.groupby("pollutant").agg(cities=("City", "size"), median_effect=("lockdown_effect", "median"),
                                       q25=("lockdown_effect", lambda s: s.quantile(0.25)),
                                       q75=("lockdown_effect", lambda s: s.quantile(0.75)),
                                       share_cities_down=("lockdown_effect", lambda s: (s < 0).mean())).reindex(pols)
    summ["wilcoxon_p"] = [stats.wilcoxon(lk.loc[lk.pollutant == p, "lockdown_effect"]).pvalue for p in pols]
    S["lockdown_summary"] = summ.round(4).reset_index().to_dict("records")
    lk.round(4).to_csv(PROCESSED / "lockdown_effects.csv", index=False)
    S["lockdown_ahmedabad"] = lk[lk["City"] == FOCUS_CITY].round(4).to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    yy = np.arange(len(pols))[::-1]
    ax.barh(yy, summ["median_effect"], color=[BLUE if x < 0 else ORANGE for x in summ["median_effect"]], height=0.55)
    ax.errorbar(summ["median_effect"], yy, xerr=[summ["median_effect"] - summ["q25"], summ["q75"] - summ["median_effect"]],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=3)
    ah = lk[lk["City"] == FOCUS_CITY].set_index("pollutant")["lockdown_effect"]
    for p, yv in zip(pols, yy):
        if p in ah.index:
            ax.scatter(ah[p], yv, marker="D", color=ORANGE, edgecolor=INK, s=40, zorder=4)
    ax.scatter([], [], marker="D", color=ORANGE, edgecolor=INK, s=40, label="Ahmedabad")
    ax.axvline(0, color=INK2, linewidth=1)
    ax.set_yticks(yy, pols)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Change during lockdown, net of the usual spring change (median city, bars = middle half)")
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.grid(axis="y", visible=False)
    no2 = summ.loc["NO2", "median_effect"]
    pm = summ.loc["PM2.5", "median_effect"]
    o3 = summ.loc["O3", "median_effect"]
    titled(ax, f"In the median city, lockdown cut NO2 by {abs(no2):.0%} and PM2.5 by {abs(pm):.0%}; ozone didn't fall",
           f"25 Mar - 31 May 2020 vs 1 Jan - 24 Mar, compared with the same windows in 2018-2019. "
           f"{int(summ['cities'].max())} cities")
    save(fig, "a4_lockdown")

    # Diwali
    dw = d.dropna(subset=["diwali_offset"]).copy()
    dw["dy"] = dw["Date"].dt.year
    rel = []
    for (c, yv), g in dw.groupby(["City", "dy"]):
        g = g.set_index("diwali_offset")["PM2.5"]
        if g.notna().sum() >= 20:
            b = g.loc[-14:-8].mean()
            if b > 0:
                rel.append((g / b).rename((c, yv)))
    R = pd.concat(rel, axis=1)
    curve = R.median(axis=1)
    pd.DataFrame({"days_from_diwali": R.index.astype(int), "median_ratio": curve.values,
                  "q25": R.quantile(0.25, axis=1).values, "q75": R.quantile(0.75, axis=1).values}).round(4) \
        .to_csv(PROCESSED / "diwali_curve.csv", index=False)
    peak_off = int(curve.idxmax())
    S["diwali"] = {"city_years": int(R.shape[1]), "peak_offset_days": peak_off, "peak_ratio": r4(curve.max()),
                   "ratio_day0": r4(curve.loc[0]), "ratio_day1": r4(curve.loc[1]),
                   "ratio_day7": r4(curve.loc[7]), "share_city_years_up_day1": r4((R.loc[1] > 1).mean())}
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ax.fill_between(R.index, R.quantile(0.25, axis=1), R.quantile(0.75, axis=1), color=BLUE, alpha=0.18, linewidth=0,
                    label="Middle half of city-years")
    ax.plot(R.index, curve, color=BLUE, linewidth=2, label="Median")
    ax.axvline(0, color=ORANGE, linewidth=1.2)
    ax.text(0.3, curve.max() * 1.02, "Diwali", color=ORANGE, fontsize=9)
    ax.axhline(1, color=INK2, linestyle=":", linewidth=1)
    ax.set_xlabel("Days from Diwali")
    ax.set_ylabel("PM2.5 vs two weeks before")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:.1f}x"))
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    titled(ax, f"PM2.5 peaks at {curve.max():.1f}x normal the day after Diwali",
           f"Median across {R.shape[1]} city-years, 2015-2019. Baseline = days 8-14 before Diwali")
    save(fig, "a5_diwali")

    # weekday NO2 (traffic)
    wk = base.dropna(subset=["NO2"]).copy()
    wd = wk.groupby(["City", "dow"])["NO2"].median().unstack()
    wd = wd[wk.groupby("City").size().reindex(wd.index) >= 300]
    sun = (wd["Sun"] / wd[["Mon", "Tue", "Wed", "Thu", "Fri"]].mean(axis=1) - 1).sort_values()
    S["sunday_no2_vs_weekday"] = sun.round(4).to_dict()
    S["sunday_no2_median_city"] = r4(sun.median())
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    ax.barh(sun.index, sun.values, color=[ORANGE if c == FOCUS_CITY else (BLUE if x < 0 else GREY)
                                          for c, x in sun.items()])
    ax.axvline(0, color=INK2, linewidth=1)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Sunday NO2 vs the weekday average (median day, 2018-2019)")
    ax.grid(axis="y", visible=False)
    titled(ax, f"Sundays have {abs(sun.median()):.0%} less NO2 in the typical city: that's the traffic signal",
           f"NO2 comes mostly from vehicle exhaust. {int((sun < 0).sum())} of {len(sun)} cities are cleaner on Sunday")
    save(fig, "a6_sunday_no2")

    # forecast skill by horizon
    fs = pd.read_csv(PROCESSED / "forecast_scores.csv")
    fb = pd.read_csv(PROCESSED / "forecast_scores_by_city.csv")
    S["forecast_scores"] = fs.round(4).to_dict("records")
    S["forecast_by_city"] = fb.round(4).to_dict("records")
    sel = fs[fs["selected"]].iloc[0]["model"]
    piv = fs.pivot(index="horizon_days", columns="model", values="mae")
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    order = ["Persistence", "Climatology", "Gradient boosting", "Ridge (log)"]
    cols = {"Persistence": GREY, "Climatology": BLUE_L, "Gradient boosting": INK2, "Ridge (log)": BLUE}
    x = np.arange(len(piv))
    for i, m in enumerate(order):
        ax.bar(x + (i - 1.5) * 0.2, piv[m], width=0.2, color=cols[m], label=m)
    ax.set_xticks(x, [f"{h} day{'s' if h > 1 else ''} ahead" for h in piv.index])
    ax.set_ylabel("Mean absolute error (ug/m3)")
    ax.legend(frameon=False, fontsize=8.5, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.grid(axis="x", visible=False)
    sk = fs[fs["model"] == sel].set_index("horizon_days")["skill_vs_persistence"]
    titled(ax, f"For tomorrow, today's reading is as good as any model; at a week out the model is "
               f"{sk.loc[7]:.0%} better",
           f"PM2.5 forecast error, 9 cities, Jul 2019 - Mar 2020 (out of time). {sel} skill vs persistence: "
           f"{sk.loc[1]:+.0%} / {sk.loc[3]:+.0%} / {sk.loc[7]:+.0%}")
    save(fig, "a7_forecast_skill")

    # 2018 -> 2019 trend
    cy = pd.read_csv(PROCESSED / "city_year_scorecard.csv")
    tr = cy[cy["year"].isin([2018, 2019]) & (cy["coverage"] >= 0.75)].pivot(index="City", columns="year",
                                                                            values="mean_pm25").dropna()
    tr["change"] = tr[2019] / tr[2018] - 1
    tr = tr.sort_values("change")
    S["pm25_2018_to_2019"] = tr.round(4).reset_index().rename(columns={2018: "y2018", 2019: "y2019"}).to_dict("records")
    S["cities_down_2018_2019"] = int((tr["change"] < 0).sum())
    S["cities_compared_2018_2019"] = int(len(tr))
    S["median_change_2018_2019"] = r4(tr["change"].median())
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    yv = np.arange(len(tr))
    ax.hlines(yv, tr[2018], tr[2019], color=GREY, linewidth=2)
    ax.scatter(tr[2018], yv, color=GREY, s=30, label="2018", zorder=3)
    ax.scatter(tr[2019], yv, color=[ORANGE if c == FOCUS_CITY else BLUE for c in tr.index], s=40, label="2019",
               zorder=4)
    ax.set_yticks(yv, tr.index)
    ax.set_xlabel("Mean PM2.5 (ug/m3), years with 75%+ valid days")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    titled(ax, f"PM2.5 fell in {S['cities_down_2018_2019']} of {len(tr)} cities from 2018 to 2019, before any lockdown",
           f"Median change {tr['change'].median():+.0%}. This is also why a 2018-trained 'normal year' over-forecasts 2019-20")
    save(fig, "a8_trend_2018_2019")

    eps = pd.read_csv(PROCESSED / "pollution_episodes.csv")
    S["episodes"] = {"count": int(len(eps)), "longest_days": int(eps["days"].max()),
                     "longest_city": eps.loc[eps["days"].idxmax(), "City"],
                     "by_city_days": eps.groupby("City")["days"].sum().sort_values(ascending=False).head(8).to_dict(),
                     "ahmedabad_count": int((eps["City"] == FOCUS_CITY).sum()),
                     "ahmedabad_longest": int(eps.loc[eps["City"] == FOCUS_CITY, "days"].max()),
                     "share_in_winter": r4((eps["season"] == "Winter").mean())}
    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
