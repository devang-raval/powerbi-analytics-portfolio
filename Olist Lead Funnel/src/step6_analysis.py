"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import INTERIM, PROCESSED, ROOT

OUT = ROOT / "images" / "analysis"
BLUE, GREY, LIGHT, INK, INK2, SURFACE = "#2a78d6", "#a3a29c", "#d9d8d3", "#0b0b0b", "#52514e", "#fcfcfb"
ORANGE = "#eb6834"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": LIGHT, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#ecebe7", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left",
})


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return c - h, c + h


def rate_table(df, by, flag, min_n=0):
    t = df.groupby(by)[flag].agg(n="size", k="sum").reset_index()
    t["rate"] = t["k"] / t["n"]
    ci = t.apply(lambda r: wilson(r["k"], r["n"]), axis=1, result_type="expand")
    t["ci_low"], t["ci_high"] = ci[0], ci[1]
    return t[t["n"] >= min_n].sort_values("rate", ascending=False).reset_index(drop=True)


def chi2(df, by, flag):
    table = pd.crosstab(df[by], df[flag])
    c, p, dof, _ = stats.chi2_contingency(table)
    return {"chi2": round(float(c), 2), "dof": int(dof), "p_value": float(f"{p:.3g}")}


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def rate_chart(t, label_col, title, subtitle, name, highlight=None, avg=None):
    t = t.sort_values("rate")
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(t) + 1.4))
    colors = [BLUE if (highlight is None or lbl in highlight) else GREY for lbl in t[label_col]]
    ax.barh(t[label_col], t["rate"], color=colors, height=0.6)
    ax.errorbar(t["rate"], t[label_col], xerr=[t["rate"] - t["ci_low"], t["ci_high"] - t["rate"]],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
    for y, (r, n) in enumerate(zip(t["rate"], t["n"])):
        ax.text(t["ci_high"].iloc[y] + 0.008, y, f"{r:.1%}  (n={n:,})", va="center", fontsize=8.5, color=INK2)
    if avg is not None:
        ax.axvline(avg, color=INK2, linestyle="--", linewidth=1)
        subtitle += f". Dashed line = average ({avg:.1%})"
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    ax.set_xlim(0, t["ci_high"].max() * 1.35)
    ax.grid(axis="y", visible=False)
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, name)


def main():
    lead = pd.read_csv(INTERIM / "labelled_lead.csv", parse_dates=["first_contact_date", "won_date", "cohort_month"])
    seller = pd.read_csv(INTERIM / "labelled_seller.csv", parse_dates=["won_date", "first_sale"])
    seller = seller.merge(lead[["mql_id", "origin_name", "channel_group", "close_speed", "days_to_close", "behaviour_primary"]], on="mql_id")
    rated = seller[seller["has_full_window"]].assign(active=lambda d: d["gmv_90d"] > 0)
    valid = lead[lead["is_valid_cohort"]]
    S = {}

    # Funnel
    S["funnel"] = {"leads_2018": int(len(valid)), "won_2018": int(valid["is_won"].sum()),
                   "conversion_2018": round(valid["is_won"].mean(), 4),
                   "rated_sellers": int(len(rated)), "active_90d": int(rated["active"].sum()),
                   "activation_rate": round(rated["active"].mean(), 4),
                   "high_value": int((rated["value_tier"] == "High").sum()),
                   "high_value_gmv_share": round(rated.loc[rated["value_tier"] == "High", "gmv_90d"].sum()
                                                 / rated["gmv_90d"].sum(), 4)}
    f = S["funnel"]
    stages = [("Leads (2018)", f["leads_2018"]), ("Deals won", f["won_2018"]),
              ("Won & rated\n(90 days observed)", f["rated_sellers"]), ("Sold in first\n90 days", f["active_90d"]),
              ("High value\n(R$1k+ in 90 days)", f["high_value"])]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh([s[0] for s in stages][::-1], [s[1] for s in stages][::-1], color=BLUE, height=0.6)
    for y, (_, v) in enumerate(stages[::-1]):
        ax.text(v * 1.1, y, f"{v:,}", va="center", color=INK, fontsize=9)
    ax.set_xscale("log")
    ax.set_xlim(30, 15000)
    ax.set_xticks([])
    ax.minorticks_off()
    ax.grid(False)
    ax.set_title("More than half of 'won' sellers never make a sale in 90 days", pad=22)
    ax.text(0, 1.02, "Lead to seller funnel, log scale. Third bar = won sellers with a full 90 days of data.",
            transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, "a1_funnel")

    # Cohort conversion: the data artifact
    coh = lead.groupby("cohort_month").agg(n=("mql_id", "size"), k=("is_won", "sum")).reset_index()
    coh = coh[coh["n"] >= 50]
    coh["rate"] = coh["k"] / coh["n"]
    S["cohorts"] = {d.strftime("%Y-%m"): round(r, 4) for d, r in zip(coh["cohort_month"], coh["rate"])}
    fig, ax = plt.subplots(figsize=(8, 3.6))
    cols = [GREY if d < pd.Timestamp("2018-01-01") else BLUE for d in coh["cohort_month"]]
    ax.bar(coh["cohort_month"].dt.strftime("%b %y"), coh["rate"], color=cols, width=0.6)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    ax.grid(axis="x", visible=False)
    ax.axvspan(-0.5, 5.5, color="#f1f0ec", zorder=0)
    ax.text(2.5, coh["rate"].max() * 0.95, "Closed-deal table starts Dec 2017:\nthese cohorts look worse than they were",
            ha="center", fontsize=8.5, color=INK2)
    ax.set_title("2017 'conversion' is a data gap, not performance", pad=22)
    ax.text(0, 1.02, "Share of leads won, by month of first contact", transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, "a2_cohort_artifact")

    # Channel conversion + downstream quality
    ch = rate_table(valid, "origin_name", "is_won")
    S["channel_conversion"] = ch.round(4).to_dict("records")
    S["channel_chi2"] = chi2(valid, "origin_name", "is_won")
    rate_chart(ch, "origin_name", "Unattributed leads convert best, so losing their source hurts",
               "Lead to won rate by origin, 2018 cohorts, 95% confidence intervals", "a3_channel_conversion",
               highlight={"Unattributed"}, avg=valid["is_won"].mean())

    grp = rate_table(rated, "channel_group", "active")
    S["channel_group_activation"] = grp.round(4).to_dict("records")
    S["channel_group_activation_chi2"] = chi2(rated, "channel_group", "active")

    # Unattributed vs everyone else, 2x2
    u = valid.assign(unattr=valid["origin_name"] == "Unattributed")
    t = pd.crosstab(u["unattr"], u["is_won"])
    S["unattributed_vs_rest"] = {"rate_unattributed": round(u[u.unattr]["is_won"].mean(), 4),
                                 "rate_rest": round(u[~u.unattr]["is_won"].mean(), 4),
                                 "share_of_leads": round(u["unattr"].mean(), 4),
                                 "share_of_wins": round(u[u.is_won]["unattr"].mean(), 4),
                                 "p_value": float(f"{stats.chi2_contingency(t)[1]:.3g}")}

    # Landing page concentration
    lp = valid.groupby("landing_page").agg(n=("mql_id", "size"), k=("is_won", "sum")).sort_values("n", ascending=False)
    lp["cum_share"] = lp["n"].cumsum() / lp["n"].sum()
    top10 = lp.head(10)
    S["landing_pages"] = {"pages": int(len(lp)), "top10_lead_share": round(top10["n"].sum() / lp["n"].sum(), 4),
                          "pages_for_80pct": int((lp["cum_share"] < 0.8).sum() + 1),
                          "top10_conversion": round(top10["k"].sum() / top10["n"].sum(), 4),
                          "rest_conversion": round(lp.iloc[10:]["k"].sum() / lp.iloc[10:]["n"].sum(), 4),
                          "top10_rates": {i: round(r, 4) for i, r in (top10["k"] / top10["n"]).items()}}
    t10 = top10.reset_index().assign(rate=lambda d: d["k"] / d["n"])
    ci = t10.apply(lambda r: wilson(r["k"], r["n"]), axis=1, result_type="expand")
    t10["ci_low"], t10["ci_high"] = ci[0], ci[1]
    rate_chart(t10, "landing_page", "Same traffic, very different results by landing page",
               "Lead to won rate for the 10 busiest landing pages, 2018 cohorts", "a4_landing_pages",
               avg=valid["is_won"].mean())

    # Close speed vs activation
    sp = rate_table(rated, "close_speed", "active").sort_values("close_speed")
    S["close_speed_activation"] = sp.round(4).to_dict("records")
    S["close_speed_chi2"] = chi2(rated, "close_speed", "active")
    S["days_to_close"] = {"median": float(seller["days_to_close"].median()),
                          "p75": float(seller["days_to_close"].quantile(0.75))}
    rate_chart(sp.assign(close_speed=sp["close_speed"].str[3:]), "close_speed",
               "Closing fast doesn't reliably mean a seller will go live",
               "Share of won sellers who sold within 90 days, by days from first contact to won",
               "a5_close_speed_activation", avg=rated["active"].mean())

    # Segment / lead type / behaviour vs activation
    seg = rate_table(rated, "business_segment", "active", min_n=20)
    S["segment_activation"] = seg.round(4).to_dict("records")
    lt = rate_table(rated, "lead_type", "active", min_n=15)
    S["lead_type_activation"] = lt.round(4).to_dict("records")
    S["lead_type_chi2"] = chi2(rated[rated["lead_type"].isin(lt["lead_type"])], "lead_type", "active")
    rate_chart(lt, "lead_type", "What kind of seller you sign matters more than how fast",
               "Share of won sellers who sold within 90 days, by lead type (n >= 15)", "a6_lead_type_activation",
               avg=rated["active"].mean())
    bh = rate_table(rated, "behaviour_primary", "active", min_n=15)
    S["behaviour_activation"] = bh.round(4).to_dict("records")
    S["behaviour_chi2"] = chi2(rated[rated["behaviour_primary"].isin(bh["behaviour_primary"])],
                               "behaviour_primary", "active")

    # Sales rep variation
    sr = rate_table(rated, "sr", "active", min_n=15)
    S["sr_activation"] = sr.round(4).to_dict("records")
    S["sr_chi2"] = chi2(rated[rated["sr"].isin(sr["sr"])], "sr", "active")
    rate_chart(sr, "sr", "Rep-to-rep gaps in seller activation are mostly noise",
               "Share of each sales rep's won sellers who sold within 90 days (reps with 15+ rated deals)",
               "a7_sales_rep_activation", avg=rated["active"].mean())

    # Time to first sale + GMV concentration
    act = rated[rated["active"]]
    S["first_sale"] = {"median_days": float(seller["days_to_first_sale"].median()),
                       "p25": float(seller["days_to_first_sale"].quantile(0.25)),
                       "p75": float(seller["days_to_first_sale"].quantile(0.75)),
                       "share_after_30d": round((seller["days_to_first_sale"].dropna() > 30).mean(), 4)}
    g = act["gmv_90d"].sort_values(ascending=False)
    S["gmv_concentration"] = {"top10pct_sellers_share": round(g.head(int(np.ceil(len(g) * 0.1))).sum() / g.sum(), 4),
                              "median_gmv_active": round(float(g.median()), 2),
                              "mean_gmv_active": round(float(g.mean()), 2),
                              "max_gmv": round(float(g.max()), 2)}
    fig, ax = plt.subplots(figsize=(8, 3.4))
    d = seller["days_to_first_sale"].dropna()
    ax.hist(d, bins=range(0, int(d.max()) + 10, 7), color=BLUE, rwidth=0.85)
    ax.axvline(d.median(), color=INK2, linestyle="--", linewidth=1)
    ax.text(d.median() + 2, ax.get_ylim()[1] * 0.9, f"median {d.median():.0f} days", color=INK2, fontsize=8.5)
    ax.set_xlabel("Days from deal won to first sale")
    ax.set_ylabel("Sellers")
    ax.grid(axis="x", visible=False)
    ax.set_title("A 'won' seller typically takes ~6 weeks to make a first sale", pad=22)
    ax.text(0, 1.02, "Sellers who made at least one sale, weekly bins", transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, "a8_time_to_first_sale")

    # Weekday pattern
    wd = valid.groupby("contact_weekday").size().reindex(
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
    S["weekday_leads"] = {k: int(v) for k, v in wd.items()}
    S["weekday_conversion_chi2"] = chi2(valid, "contact_weekday", "is_won")

    # Lead tier validation + forecast
    val = pd.read_csv(PROCESSED / "lead_tier_validation.csv")
    S["lead_tiers"] = val.round(4).to_dict("records")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.bar(val["tier"], val["conversion"], color=[BLUE, "#7aa9e6", GREY], width=0.55)
    for x, (r, n, sw) in enumerate(zip(val["conversion"], val["leads"], val["share_of_wins"])):
        ax.text(x, r + 0.006, f"{r:.1%} won\n{n:,} leads, {sw:.0%} of wins", ha="center", fontsize=8.5, color=INK2)
    ax.axhline(val["won"].sum() / val["leads"].sum(), color=INK2, linestyle="--", linewidth=1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    ax.set_ylim(0, val["conversion"].max() * 1.45)
    ax.grid(axis="x", visible=False)
    ax.set_title("Hot leads convert at 3.5x the rate of Cold ones on unseen data", pad=22)
    ax.text(0, 1.02, f"Out-of-time test, Apr-May 2018 leads (model trained on Jan-Mar). AUC {val['test_auc'].iloc[0]:.2f}",
            transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, "a10_lead_tier_validation")

    fc = pd.read_csv(PROCESSED / "fact_lead_forecast.csv", parse_dates=["date"])
    daily = fc.set_index("date")
    is_fc = daily["forecast"].notna()
    daily = pd.DataFrame({"value": daily["actual"].fillna(daily["forecast"]),
                          "low": daily["actual"].fillna(daily["forecast_low"]),
                          "high": daily["actual"].fillna(daily["forecast_high"]),
                          "is_fc": is_fc, "days": 1})
    wk = daily.resample("W-MON", label="left", closed="left").agg(
        {"value": "sum", "low": "sum", "high": "sum", "is_fc": ["any", "all"], "days": "sum"})
    wk.columns = ["value", "low", "high", "any_fc", "is_fc", "days"]
    wk = wk[(wk["days"] == 7) & (wk["any_fc"] == wk["is_fc"])]  # complete weeks only
    wk["actual"] = wk["value"].where(~wk["is_fc"])
    wk["forecast_low"] = wk["low"].where(wk["is_fc"])
    wk["forecast_high"] = wk["high"].where(wk["is_fc"])
    last_actual = wk.index[~wk["is_fc"]][-1]
    wk["forecast"] = wk["value"].where(wk["is_fc"] | (wk.index == last_actual))
    wk.loc[last_actual, ["forecast_low", "forecast_high"]] = wk.loc[last_actual, "value"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(wk.index, wk["actual"], color=INK, linewidth=2, label="Actual")
    ax.plot(wk.index, wk["forecast"], color=BLUE, linewidth=2, label="Forecast")
    ax.fill_between(wk.index, wk["forecast_low"], wk["forecast_high"], color=BLUE, alpha=0.15, linewidth=0,
                    label="80% range")
    ax.set_ylabel("Leads per week")
    ax.legend(frameon=False, loc="lower left", ncol=3, fontsize=8.5)
    ax.set_title("Lead flow is expected to hold at roughly 285 a week", pad=22)
    ax.text(0, 1.02, "Weekly MQLs (complete weeks), ETS model with damped trend + weekly seasonality",
            transform=ax.transAxes, fontsize=9, color=INK2)
    save(fig, "a11_lead_forecast")
    S["forecast_weekly_base"] = round(float(wk.loc[wk["is_fc"], "forecast"].mean()), 1)
    S["backtest"] = pd.read_csv(PROCESSED / "forecast_backtest_scores.csv").round(4).to_dict("records")

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(OUT.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
