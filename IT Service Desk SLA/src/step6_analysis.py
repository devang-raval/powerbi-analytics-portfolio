"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from config import CHARTS, HOLIDAYS as HOLIDAY_NAMES, INTERIM, PING_PONG, PROCESSED, ROOT

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
PCT = PercentFormatter(1, decimals=0)


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return round(float(x), 4)


def rate_table(df, by):
    t = df.groupby(by).agg(tickets=("number", "size"), breached=("breached", "sum"), sla_rate=("made_sla", "mean"),
                           median_res_hours=("resolution_hours", "median"))
    return t.round(4).reset_index().to_dict("records")


def main():
    inc = pd.read_csv(INTERIM / "labelled_incidents.csv", parse_dates=["opened_at"])
    daily = pd.read_csv(INTERIM / "daily.csv", parse_dates=["date"])
    weekly = pd.read_csv(INTERIM / "weekly.csv", parse_dates=["opened_week"])
    meta = json.loads((INTERIM / "meta.json").read_text())
    w = inc[inc["in_window"] == 1]
    st = w[w["period"] == "Steady state"]
    stab = w[w["period"] == "Stabilisation"]
    S = {"steady_start": meta["steady_start"]}
    S["headline"] = {"events": int(inc["events"].sum()), "incidents": int(len(inc)), "in_window": int(len(w)),
                     "steady_tickets": int(len(st)), "stabilisation_tickets": int(len(stab)),
                     "sla_window": r4(w["made_sla"].mean()), "sla_steady": r4(st["made_sla"].mean()),
                     "sla_stabilisation": r4(stab["made_sla"].mean()),
                     "median_res_steady_h": r4(st["resolution_hours"].median()),
                     "median_res_stabilisation_h": r4(stab["resolution_hours"].median()),
                     "breaches_steady": int(st["breached"].sum())}

    # stabilisation
    wk = w.groupby("opened_week").agg(tickets=("number", "size"), sla=("made_sla", "mean"),
                                      median_res_h=("resolution_hours", "median"),
                                      reassign=("reassignment_count", "mean")).reset_index()
    wk["opened_week"] = pd.to_datetime(wk["opened_week"])
    eow = daily.set_index("date")["backlog_end_of_day"]
    wk["backlog_end_of_week"] = [eow.loc[:d + pd.Timedelta(days=6)].iloc[-1] for d in wk["opened_week"]]
    S["weekly"] = wk.assign(opened_week=wk["opened_week"].dt.strftime("%Y-%m-%d")).round(4).to_dict("records")
    worst = wk.loc[wk["sla"].idxmin()]
    peak = daily.loc[daily["backlog_end_of_day"].idxmax()]
    steady_bl = daily[daily["period"] == "Steady state"]["backlog_end_of_day"]
    S["stabilisation"] = {"worst_week": worst["opened_week"].strftime("%Y-%m-%d"), "worst_week_sla": r4(worst["sla"]),
                          "worst_week_median_res_h": r4(worst["median_res_h"]),
                          "backlog_peak": int(peak["backlog_end_of_day"]),
                          "backlog_peak_date": peak["date"].strftime("%Y-%m-%d"),
                          "backlog_steady_median": int(steady_bl.median()),
                          "late_may_median_res_h": r4(wk.iloc[-3:]["median_res_h"].median())}
    fig, axes = plt.subplots(3, 1, figsize=(8.5, 6.4), sharex=True, gridspec_kw={"hspace": 0.35})
    x = wk["opened_week"]
    cols = [ORANGE if d < pd.Timestamp(meta["steady_start"]) else BLUE for d in x]
    axes[0].bar(x, wk["sla"], width=5, color=cols)
    axes[0].yaxis.set_major_formatter(PCT)
    axes[0].set_ylabel("SLA met")
    axes[1].bar(x, wk["median_res_h"], width=5, color=cols)
    axes[1].set_ylabel("Median hours\nto resolve")
    axes[2].plot(daily["date"], daily["backlog_end_of_day"], color=INK2, linewidth=1.8)
    axes[2].set_ylabel("Open tickets")
    for a in axes:
        a.grid(axis="x", visible=False)
    axes[2].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    titled(axes[0], f"The desk took four weeks to settle: SLA went from {worst['sla']:.0%} to over 70%",
           f"Weekly, by week opened. Orange = stabilisation (before {pd.Timestamp(meta['steady_start']):%d %b}), "
           "blue = steady state")
    save(fig, "a1_stabilisation")

    # daily volume & holidays
    sd = daily[daily["period"] == "Steady state"]
    work_med = sd.loc[sd["day_type"] == "Working day", "opened"].median()
    S["volume"] = {"working_day_median": r4(work_med),
                   "weekend_median": r4(sd.loc[sd["day_type"] == "Weekend", "opened"].median()),
                   "holidays": daily[daily["day_type"].isin(["Holiday", "Bridge day"])][["date", "day_type", "opened"]]
                   .assign(date=lambda t: t["date"].dt.strftime("%Y-%m-%d")).to_dict("records"),
                   "by_dow_working_median": sd[sd["day_type"] == "Working day"].groupby("dow")["opened"].median()
                   .round(1).to_dict()}
    hol = daily[daily["day_type"].isin(["Holiday", "Bridge day"]) & (daily["date"].dt.dayofweek < 5)]
    hol_lbl = hol[hol["day_type"] == "Holiday"]
    S["volume"]["weekday_holiday_drop"] = r4(1 - hol["opened"].mean() / work_med)
    mon = S["volume"]["by_dow_working_median"]["Mon"]
    others = np.median([v for k, v in S["volume"]["by_dow_working_median"].items() if k != "Mon"])
    S["volume"]["monday_uplift"] = r4(mon / others - 1)
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    cmap = {"Working day": BLUE, "Weekend": GREY, "Holiday": ORANGE, "Bridge day": ORANGE}
    ax.bar(daily["date"], daily["opened"], color=daily["day_type"].map(cmap), width=0.8)
    for _, r in hol_lbl.iterrows():
        ax.text(r["date"], r["opened"] + 15, HOLIDAY_NAMES[r["date"].strftime("%Y-%m-%d")], ha="center",
                fontsize=7.5, color=INK2, rotation=90, va="bottom")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    ax.set_ylabel("Tickets opened")
    ax.grid(axis="x", visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in [BLUE, GREY, ORANGE]]
    ax.legend(handles, ["Working day", "Weekend", "Public holiday / bridge day"], frameon=False, fontsize=8.5,
              loc="upper right", ncol=3)
    ax.set_ylim(0, daily["opened"].max() * 1.18)
    titled(ax, f"Volume drops {S['volume']['weekday_holiday_drop']:.0%} on weekday holidays and the bridge days after them",
           "Tickets opened per day. Every weekday dip lines up with a Brazilian national holiday or the Friday after one")
    save(fig, "a2_daily_volume")

    # priority inversion
    pr = st.groupby("priority").agg(tickets=("number", "size"), sla=("made_sla", "mean"),
                                    median_res_h=("resolution_hours", "median"))
    S["priority_steady"] = pr.round(4).reset_index().to_dict("records")
    S["chi2_p_priority"] = float(f"{stats.chi2_contingency(pd.crosstab(st['priority'], st['breached']))[1]:.3g}")
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.2), gridspec_kw={"wspace": 0.35})
    labels = [p.split(" - ")[1] for p in pr.index]
    col = [ORANGE, ORANGE, BLUE, BLUE]
    axes[0].barh(labels, pr["sla"], color=col)
    axes[0].xaxis.set_major_formatter(PCT)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("SLA met")
    for i, (v, n) in enumerate(zip(pr["sla"], pr["tickets"])):
        axes[0].text(v + 0.02, i, f"{v:.0%}  (n={n:,})", va="center", fontsize=8.5, color=INK2)
    axes[0].set_xlim(0, 1.3)
    axes[0].set_xticks([0, 0.25, 0.5, 0.75, 1])
    axes[1].barh(labels, pr["median_res_h"], color=col)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Median hours to resolve")
    for i, v in enumerate(pr["median_res_h"]):
        axes[1].text(v + 1, i, f"{v:.1f}h", va="center", fontsize=8.5, color=INK2)
    axes[1].set_xlim(0, pr["median_res_h"].max() * 1.3)
    for a in axes:
        a.grid(axis="y", visible=False)
    crit = pr.loc["1 - Critical"]
    titled(axes[0], f"Only {crit['sla']:.0%} of Critical tickets meet SLA, and they take the longest to fix",
           "Steady state (from 28 Mar). Critical and High are slower than Moderate, the opposite of what priority means")
    save(fig, "a3_priority")

    # handoffs
    st = st.assign(reassign_band=st["reassignment_count"].clip(upper=5))
    ho = st.groupby("reassign_band").agg(tickets=("number", "size"), sla=("made_sla", "mean"))
    S["handoffs"] = ho.round(4).reset_index().to_dict("records")
    slope = np.polyfit(ho.index[:5], ho["sla"].iloc[:5], 1)[0]
    pp = st[st["ping_pong"] == 1]
    S["ping_pong"] = {"tickets": int(len(pp)), "share_of_tickets": r4(len(pp) / len(st)),
                      "breach_rate": r4(pp["breached"].mean()), "breach_rate_others": r4(st.loc[st.ping_pong == 0, "breached"].mean()),
                      "share_of_breaches": r4(pp["breached"].sum() / st["breached"].sum()),
                      "median_res_h": r4(pp["resolution_hours"].median()),
                      "sla_points_per_handoff": r4(slope)}
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    xl = [str(i) for i in ho.index[:-1]] + ["5+"]
    ax.bar(xl, ho["sla"], color=[BLUE] * PING_PONG + [ORANGE] * (len(ho) - PING_PONG), width=0.6)
    for i, (v, n) in enumerate(zip(ho["sla"], ho["tickets"])):
        ax.text(i, v + 0.02, f"{v:.0%}\n(n={n:,})", ha="center", fontsize=8.5, color=INK2)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1.15)
    ax.set_xlabel("Times the ticket was reassigned")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Each handoff costs about {abs(slope) * 100:.0f} points of SLA",
           f"SLA met by number of reassignments, steady state. Orange = 'ping-pong' tickets ({PING_PONG}+ handoffs): "
           f"{S['ping_pong']['share_of_tickets']:.0%} of tickets, {S['ping_pong']['share_of_breaches']:.0%} of breaches")
    save(fig, "a4_handoffs")

    # routing, waiting, callers
    l1 = st["first_group"] == "Group 70"
    S["routing"] = {"via_group70_share": r4(l1.mean()), "via_group70_breach": r4(st.loc[l1, "breached"].mean()),
                    "direct_breach": r4(st.loc[~l1, "breached"].mean()),
                    "group70_resolves_own_share": r4((st.loc[l1, "final_group"] == "Group 70").mean()),
                    "changed_group_breach": r4(st.loc[st.changed_group == 1, "breached"].mean()),
                    "same_group_breach": r4(st.loc[st.changed_group == 0, "breached"].mean())}
    S["awaiting_user"] = {"share": r4(st["ever_awaiting_user"].mean()),
                          "breach": r4(st.loc[st.ever_awaiting_user, "breached"].mean()),
                          "breach_others": r4(st.loc[~st.ever_awaiting_user, "breached"].mean())}
    fc_calls = w.groupby("caller_id").size()
    S["callers"] = {"callers": int(fc_calls.size), "frequent_callers": int((fc_calls >= 20).sum()),
                    "frequent_share_of_tickets": r4(w["frequent_caller"].mean()),
                    "frequent_breach": r4(st.loc[st.frequent_caller == 1, "breached"].mean()),
                    "others_breach": r4(st.loc[st.frequent_caller == 0, "breached"].mean()),
                    "top_caller_tickets": int(fc_calls.max())}
    S["by_dow_steady"] = rate_table(st, "opened_dow")
    S["by_contact_steady"] = rate_table(st, "contact_type")

    # model
    sc = pd.read_csv(PROCESSED / "breach_model_scores.csv")
    gains = pd.read_csv(PROCESSED / "breach_gains_curve.csv")
    imp = pd.read_csv(PROCESSED / "breach_feature_importance.csv")
    tiers = pd.read_csv(PROCESSED / "risk_tier_validation.csv")
    S["model_scores"] = sc.round(4).to_dict("records")
    S["feature_importance"] = imp.round(4).to_dict("records")
    S["risk_tiers_steady_oof"] = tiers.round(4).to_dict("records")
    sel = sc[sc["selected"]].iloc[0]
    base = sc[sc["model"].str.contains("baseline")].iloc[0]
    g = gains[gains["model"] == sel["model"]]
    gb = gains[gains["model"] == base["model"]]
    at20 = g.iloc[(g["share_reviewed"] - 0.2).abs().argmin()]["share_of_breaches_caught"]
    at20b = gb.iloc[(gb["share_reviewed"] - 0.2).abs().argmin()]["share_of_breaches_caught"]
    S["gains_at_20pct"] = {"model": r4(at20), "priority_only": r4(at20b)}
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.plot(g["share_reviewed"], g["share_of_breaches_caught"], color=BLUE, linewidth=2, label=sel["model"])
    ax.plot(gb["share_reviewed"], gb["share_of_breaches_caught"], color=ORANGE, linewidth=1.6,
            label="Priority only (what the desk uses today)")
    ax.plot([0, 1], [0, 1], color=GREY, linestyle="--", linewidth=1, label="Random")
    ax.scatter([0.2], [at20], color=BLUE, zorder=3)
    ax.text(0.22, at20 - 0.07, f"Riskiest 20% of new tickets -> {at20:.0%} of breaches", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Share of new tickets flagged (highest risk first)")
    ax.set_ylabel("Share of breaches caught")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    titled(ax, f"Scoring tickets at open finds {at20:.0%} of breaches in the riskiest 20%",
           f"Out-of-time test: trained on tickets before 9 May, tested on {int(sel['test_tickets']):,} after. "
           f"AUC {sel['auc']:.2f} vs {base['auc']:.2f} for priority alone")
    save(fig, "a5_breach_gains")

    # forecast
    fsc = pd.read_csv(PROCESSED / "forecast_backtest_scores.csv")
    bt = pd.read_csv(PROCESSED / "forecast_backtest.csv", parse_dates=["date"])
    fc = pd.read_csv(PROCESSED / "fact_volume_forecast.csv", parse_dates=["date"])
    tot = json.loads((INTERIM / "forecast_total.json").read_text())
    S["forecast_scores"] = fsc.round(4).to_dict("records")
    S["forecast"] = {k: r4(v) for k, v in tot.items()}
    S["forecast"]["working_day_mean"] = r4(fc.loc[fc.day_type == "Working day", "forecast"].mean())
    best = fsc[fsc["selected"]].iloc[0]
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    hist = sd[sd["date"] >= sd["date"].max() - pd.Timedelta(days=34)]
    ax.plot(hist["date"], hist["opened"], color=INK2, linewidth=1.4, marker="o", markersize=2.5, label="Actual")
    b = bt[bt["model"] == best["model"]]
    ax.plot(b["date"], b["forecast"], color=BLUE_L, linewidth=1.6, linestyle="--", label="Backtest (holdout)")
    ax.plot(fc["date"], fc["forecast"], color=BLUE, linewidth=2, label="Forecast")
    ax.fill_between(fc["date"], fc["low"], fc["high"], color=BLUE, alpha=0.18, linewidth=0, label="80% range")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    ax.set_ylabel("Tickets opened")
    ax.legend(frameon=False, fontsize=8.5, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    nm = fsc[fsc["model"] == "Seasonal naive"].iloc[0]
    titled(ax, f"About {tot['forecast']:,.0f} tickets in the next two weeks, and ~{tot['expected_breaches']:,.0f} "
               "likely breaches", f"Calendar model with trend: {best['wape']:.0%} error on a 21-day holdout vs "
               f"{nm['wape']:.0%} for 'same as last week'. 80% range held {best['holdout_80pct_coverage']:.0%} of holdout days")
    save(fig, "a6_volume_forecast")

    # group scorecard
    gs = pd.read_csv(PROCESSED / "group_scorecard.csv")
    S["group_scorecard_counts"] = gs["scorecard"].value_counts().to_dict()
    S["resolver_avg_sla"] = r4(gs["resolver_avg_sla"].iloc[0])
    S["group_scorecard"] = gs.round(4).to_dict("records")
    top = gs.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    cmap = {"Service desk (L1)": BLUE, "Above resolver average": GREEN, "In line": GREY,
            "Below resolver average": ORANGE}
    y = np.arange(len(top))
    ax.errorbar(top["sla_rate"], y, xerr=[top["sla_rate"] - top["ci_low"], top["ci_high"] - top["sla_rate"]],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
    ax.scatter(top["sla_rate"], y, color=top["scorecard"].map(cmap), s=45, zorder=3)
    ax.axvline(gs["resolver_avg_sla"].iloc[0], color=INK2, linestyle="--", linewidth=1)
    ax.set_yticks(y, [f"{g}  ({n:,})" for g, n in zip(top["final_group"], top["tickets"])])
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("SLA met (95% interval). Dashed line = resolver-group average (excludes the L1 desk)")
    ax.grid(axis="y", visible=False)
    handles = [plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markersize=8) for c in cmap.values()]
    ax.legend(handles, list(cmap), frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.13),
              ncol=4)
    nb = S["group_scorecard_counts"].get("Below resolver average", 0)
    na = S["group_scorecard_counts"].get("Above resolver average", 0)
    n2 = len(gs) - 1
    titled(ax, f"{nb} of {n2} resolver groups are clearly below average, {na} clearly above",
           "15 busiest groups by tickets resolved (in brackets), steady state. Not adjusted for how hard their tickets are")
    save(fig, "a7_group_scorecard")

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
