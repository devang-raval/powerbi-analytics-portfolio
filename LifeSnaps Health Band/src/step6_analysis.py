"""Charts and statistics behind reports/analysis_findings.md.

Effects of a short night compare each person with themselves; the 95% intervals resample participants.
"""
import json
import textwrap

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from config import (CHARTS, INTERIM, PROCESSED, RANDOM_STATE, ROOT, SHORT_SLEEP_H, VALID_DAY_HR_MINUTES,
                    WINDOW_DAYS)

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left", "text.parse_math": False})
PCT = PercentFormatter(1, decimals=0)
BOOT = 1000


def titled(ax, title, sub, width=118):
    sub = textwrap.fill(sub, width)
    ax.set_title(title, pad=22 + 11 * sub.count("\n"))
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2, va="bottom")


def suptitled(fig, title, sub, width=125, panel_titles=True):
    """Title and subtitle above a row of panels."""
    sub = textwrap.fill(sub, width)
    H = fig.get_figheight()
    lines = sub.count("\n") + 1
    need = 0.32 + 0.17 * lines + (0.35 if panel_titles else 0.1)    # inches
    fig.subplots_adjust(top=1 - need / H)
    fig.text(0.01, 1 - 0.04 / H, title, fontsize=12, fontweight="bold", color=INK, ha="left", va="top")
    fig.text(0.01, 1 - 0.34 / H, sub, fontsize=9, color=INK2, ha="left", va="top")


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return None if pd.isna(x) else round(float(x), 4)


def within_effect(df, x, y, rng, ratio=False, min_each=3):
    """Average within-person difference in y between x = 1 and x = 0, with a bootstrap CI."""
    t = df.dropna(subset=[x, y])
    g = t.groupby(["participant", x])[y].agg(["mean", "size"]).unstack(x)
    g = g[(g[("size", 0.0)] >= min_each) & (g[("size", 1.0)] >= min_each)]
    diff = (g[("mean", 1.0)] / g[("mean", 0.0)] - 1) if ratio else (g[("mean", 1.0)] - g[("mean", 0.0)])
    diff = diff.values
    boots = [rng.choice(diff, len(diff), replace=True).mean() for _ in range(BOOT)]
    return {"effect": float(diff.mean()), "low": float(np.quantile(boots, 0.025)),
            "high": float(np.quantile(boots, 0.975)), "participants": int(len(diff)),
            "days_x1": int(g[("size", 1.0)].sum()), "days_x0": int(g[("size", 0.0)].sum())}


def main():
    L = pd.read_pickle(INTERIM / "labelled.pkl")
    d, pt, h, sv = L["days"], L["participants"], L["hourly"], L["surveys"]
    rng = np.random.default_rng(RANDOM_STATE)
    raw = pd.read_pickle(INTERIM / "clean.pkl")["daily"]
    w = d[d["in_window"] == 1]
    v = d[d["valid_day"] == 1]
    S = {"headline": {"participants": int(len(pt)), "participants_with_valid_days": int(pt["adherence"].notna().sum()),
                      "raw_rows": int(len(raw)), "first_date": str(raw["date"].min().date()),
                      "last_date": str(raw["date"].max().date()), "valid_days": int(d["valid_day"].sum()),
                      "rounds": pt["round"].value_counts().to_dict(),
                      "median_steps_valid_day": r4(v["steps_valid"].median()),
                      "median_sleep_hours": r4(d["sleep_ok"].median()),
                      "median_resting_hr": r4(v["resting_hr_valid"].median()),
                      "ema_answered_share_raw_rows": r4(raw["ema_answered"].mean())}}

    # wear reality
    bands = pd.cut(raw["hr_minutes"].fillna(0), [-1, 0, 299, VALID_DAY_HR_MINUTES - 1, 1199, 1440],
                   labels=["No heart-rate\nsignal", "Under 5 h", "5-10 h", "10-20 h", "20 h+"])
    wr = raw.assign(band=bands).groupby("band", observed=False).agg(
        days=("date", "size"), calories=("calories", "median"), steps=("steps", "median"),
        steps_share=("steps", lambda s_: s_.notna().mean()), sedentary=("sedentary_minutes", "median"))
    wr["share"] = wr["days"] / wr["days"].sum()
    S["wear_bands"] = {k.replace("\n", " "): {"share": r4(r["share"]), "median_calories": r4(r["calories"]),
                                              "median_steps": r4(r["steps"]), "share_with_steps": r4(r["steps_share"]),
                                              "median_sedentary": r4(r["sedentary"])}
                       for k, r in wr.iterrows()}
    S["share_raw_rows_valid"] = r4(raw["valid_day"].mean())
    nosig = wr.iloc[0]
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    cols = [GREY, BLUE_L, BLUE_L, BLUE, BLUE]
    ax.bar(range(len(wr)), wr["share"], color=cols, width=0.62)
    for i, (k, r) in enumerate(wr.iterrows()):
        st = (f"steps on {r['steps_share']:.0%} of days" if r["steps_share"] < 0.5
              else f"{r['steps']:,.0f} steps")
        ax.text(i, r["share"] + 0.012, f"{r['share']:.0%}\n{st}\n{r['calories']:,.0f} kcal", ha="center",
                fontsize=8, color=INK2, va="bottom")
    ax.set_xticks(range(len(wr)), wr.index, fontsize=9)
    ax.set_xlabel("Hours of heart-rate signal that day (wear time)")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, wr["share"].max() * 1.35)
    ax.grid(axis="x", visible=False)
    titled(ax, f"{nosig['share']:.0%} of participant-days have no wear at all, yet Fitbit still logs "
               f"{nosig['calories']:,.0f} kcal",
           f"All {len(raw):,} daily rows by wear time, with median steps and calories. On no-signal days Fitbit "
           f"fills in resting-metabolism calories and {nosig['sedentary']:,.0f} 'sedentary' minutes. "
           f"Only days with 10+ hours of signal ({raw['valid_day'].mean():.0%} of rows) count as valid")
    save(fig, "a1_wear_reality")

    # engagement curve by round + dropout
    cur = w.groupby(["round", "study_day"])["valid_day"].mean().unstack(0)
    sm7 = cur.rolling(7, center=True, min_periods=1).mean()
    wk = w.groupby("study_week")["valid_day"].mean()
    p70 = pt[pt["adherence"].notna()]
    S["engagement"] = {"window_days": WINDOW_DAYS, "adherence_mean": r4(p70["adherence"].mean()),
                       "adherence_median": r4(p70["adherence"].median()),
                       "week1_share": r4(wk[1]), "week8_share": r4(wk[8]),
                       "dropped_out": int(p70["dropped_out"].sum()), "dropped_out_share": r4(p70["dropped_out"].mean()),
                       "by_round": p70.groupby("round")[["adherence", "dropped_out"]].mean().round(4).to_dict("index"),
                       "tiers": pt["engagement_tier"].value_counts().to_dict(),
                       "late_starters": int((pt["late_start_days"] >= 14).sum()),
                       "dropout_median_last_day": r4(p70.loc[p70["dropped_out"] == 1, "last_valid_day"].median())}
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    for (col, c), dy in zip(zip(sm7.columns, [BLUE, ORANGE]), [0.02, -0.02]):
        ax.plot(sm7.index, sm7[col], color=c, linewidth=2)
        n_ = p70["round"].eq(col).sum()
        ax.text(WINDOW_DAYS + 0.8, sm7[col].iloc[-1] + dy, f"{col.split(' (')[0]} ({n_} people)", color=c,
                fontsize=9, va="center")
    for k in range(1, 9):
        ax.axvline(7 * k + 0.5, color="#ecebe7", linewidth=0.8, zorder=0)
    ax.set_xlim(1, WINDOW_DAYS + 12)
    ax.set_ylim(0.4, 1.02)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Study day (day 1 = first valid day)")
    ax.set_ylabel("Participants with a valid day")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Week 1: {wk[1]:.0%} wear the band each day. Week 8: {wk[8]:.0%}",
           f"7-day smoothed share of each round wearing the band 10+ hours. The two rounds, five months apart, decay "
           f"almost identically. {int(p70['dropped_out'].sum())} of {len(p70)} participants ({p70['dropped_out'].mean():.0%}) "
           "stopped completely (no valid day in the last two weeks of their 8)")
    save(fig, "a2_engagement_curve")

    # engagement forecast
    es = pd.read_csv(PROCESSED / "engagement_forecast_scores.csv")
    ec = pd.read_csv(PROCESSED / "engagement_backtest_curves.csv")
    plan = pd.read_csv(PROCESSED / "fact_engagement_forecast.csv")
    summ = pd.read_csv(PROCESSED / "engagement_forecast_summary.csv").iloc[0]
    S["engagement_forecast_scores"] = es.round(4).to_dict("records")
    S["engagement_forecast_summary"] = {k: (r4(v_) if isinstance(v_, (int, float, np.floating, np.integer)) else v_)
                                        for k, v_ in summ.items()}
    best = es[es["selected"]].iloc[0]
    flat = es[es["model"] == "Flat week-1 rate"].iloc[0]
    b = ec[ec["model"] == best["model"]]
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    ax.scatter(b["study_day"], b["actual_round2"], s=12, color=ORANGE, label="Round 2 actual (daily)", zorder=3)
    ax.plot(b["study_day"], b["predicted"], color=BLUE, linewidth=2, label=f"{best['model']} fitted on Round 1")
    fl = ec[ec["model"] == "Flat week-1 rate"]
    ax.plot(fl["study_day"], fl["predicted"], color=GREY, linewidth=1.4, linestyle="--",
            label="Flat week-1 rate (what most plans assume)")
    ax.fill_between(plan["study_day"], plan["low"], plan["high"], color=BLUE, alpha=0.12, linewidth=0,
                    label="Planning range, both rounds (80%)")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0.4, 1.02)
    ax.set_xlabel("Study day")
    ax.set_ylabel("Share wearing the band")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    titled(ax, f"Fitted on Round 1, a straight decay line predicted Round 2 within {best['mae_daily_share'] * 100:.1f} "
               "points a day",
           f"Out-of-cohort test. Assuming week-1 wear holds overestimates the data by "
           f"{flat['error_valid_days_pct']:.0%}. For a new 100-person, 8-week study plan on about "
           f"{summ['expected_valid_participant_days']:,.0f} valid participant-days (80% range {summ['low']:,.0f}-"
           f"{summ['high']:,.0f}) out of {summ['max_possible']:,.0f}")
    save(fig, "a3_engagement_forecast")

    # personal baselines
    rh = v.groupby("participant")["resting_hr_valid"].agg(["median", lambda s: s.quantile(0.1),
                                                           lambda s: s.quantile(0.9), "count", "std"])
    rh.columns = ["median", "p10", "p90", "days", "sd"]
    rh = rh[rh["days"] >= 14].sort_values("median")
    rf = pd.read_csv(PROCESSED / "rhr_forecast_scores.csv")
    S["rhr_forecast_scores"] = rf.round(4).to_dict("records")
    between_sd = rh["median"].std()
    within_sd = np.sqrt((rh["sd"] ** 2).mean())
    icc = between_sd ** 2 / (between_sd ** 2 + within_sd ** 2)
    S["resting_hr"] = {"participants": int(len(rh)), "lowest_median": r4(rh["median"].min()),
                       "highest_median": r4(rh["median"].max()), "between_person_sd": r4(between_sd),
                       "within_person_sd": r4(within_sd), "icc": r4(icc),
                       "day_to_day_change_sd": r4(d.groupby("participant")["resting_hr_valid"].diff().std())}
    mae = rf.set_index("model")["mae_bpm"]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    x = np.arange(len(rh))
    ax.vlines(x, rh["p10"], rh["p90"], color=BLUE_L, linewidth=3)
    ax.scatter(x, rh["median"], color=BLUE, s=14, zorder=3)
    ax.axhline(v["resting_hr_valid"].mean(), color=GREY, linestyle="--", linewidth=1)
    ax.text(1, v["resting_hr_valid"].mean() + 0.6, f"population average {v['resting_hr_valid'].mean():.0f} bpm",
            fontsize=8, color=INK2)
    ax.set_xticks([])
    ax.set_xlabel(f"{len(rh)} participants, sorted by their typical resting heart rate")
    ax.set_ylabel("Resting heart rate (bpm)")
    ax.grid(axis="x", visible=False)
    titled(ax, f"People differ by {rh['median'].max() - rh['median'].min():.0f} bpm; one person's normal range is "
               "a few bpm. Health labels must be personal",
           f"Dot = participant's median on valid days, bar = their 10th-90th percentile. {icc:.0%} of all variation "
           f"is between people. Next-day error: population average {mae['Population average']:.1f} bpm, personal "
           f"28-day baseline {mae['Personal 28-day baseline']:.1f}, yesterday's value {mae[chr(89) + 'esterday' + chr(39) + 's value']:.1f} "
           "(Fitbit's resting HR is already smoothed)")
    save(fig, "a4_personal_baseline")

    # what a short night does (within-person)
    eff = {}
    vv = v.copy()
    vv["tired"], vv["rested"] = vv["TIRED"], vv["RESTED/RELAXED"]
    eff["Feel tired (check-ins)"] = within_effect(vv, "short_sleep", "tired", rng)
    eff["Feel rested (check-ins)"] = within_effect(vv, "short_sleep", "rested", rng)
    eff["Stress score (1-100, higher = calmer)"] = within_effect(vv, "short_sleep", "stress_score", rng)
    eff["Steps"] = within_effect(vv, "short_sleep", "steps_valid", rng, ratio=True)
    eff["Resting heart rate (bpm)"] = within_effect(vv, "short_sleep", "resting_hr_valid", rng)
    S["short_sleep_effects"] = {k: {kk: r4(vv_) if isinstance(vv_, float) else vv_ for kk, vv_ in e.items()}
                                for k, e in eff.items()}
    S["short_sleep_share"] = r4(d["short_sleep"].mean())
    fig, axes = plt.subplots(1, 5, figsize=(10.5, 3.4))
    short_t = {"Feel tired (check-ins)": "Feel tired\n(check-ins, pts)", "Feel rested (check-ins)":
               "Feel rested\n(check-ins, pts)", "Stress score (1-100, higher = calmer)": "Stress score\n(higher = calmer)",
               "Steps": "Steps\n(% vs usual)", "Resting heart rate (bpm)": "Resting HR\n(bpm)"}
    fmt = {"Feel tired (check-ins)": ("pts", 100), "Feel rested (check-ins)": ("pts", 100),
           "Stress score (1-100, higher = calmer)": ("", 1), "Steps": ("%", 100), "Resting heart rate (bpm)": ("", 1)}
    for ax, (k, e) in zip(axes, eff.items()):
        unit, mult = fmt[k]
        sig = e["low"] > 0 or e["high"] < 0
        col = ORANGE if sig else GREY
        ax.hlines(0, e["low"] * mult, e["high"] * mult, color=col, linewidth=3)
        ax.scatter([e["effect"] * mult], [0], color=col, s=50, zorder=3)
        ax.axvline(0, color=INK2, linewidth=1, linestyle="--")
        ax.set_yticks([])
        lim = max(abs(e["low"]), abs(e["high"])) * mult * 1.4
        ax.set_xlim(-lim, lim)
        ax.set_title(short_t[k], fontsize=9, fontweight="bold", loc="center")
        ax.text(0.5, 0.78, f"{e['effect'] * mult:+.1f}{'%' if unit == '%' else ''}", transform=ax.transAxes,
                ha="center", fontsize=10, fontweight="bold", color=col)
        ax.text(0.5, 0.06, f"{e['participants']} people", transform=ax.transAxes, ha="center", fontsize=8,
                color=INK2)
        ax.set_ylim(-1, 1)
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="x", labelsize=7.5)
    sl = eff["Feel tired (check-ins)"]
    suptitled(fig, f"After a night under {SHORT_SLEEP_H:.0f} hours people feel it: "
                   f"{sl['effect'] * 100:.1f} points more likely to report feeling tired",
              "Each person's short nights compared with their own other nights; 95% interval from resampling "
              f"participants; orange = interval excludes zero. The watch agrees, faintly: resting HR "
              f"{eff['Resting heart rate (bpm)']['effect']:+.1f} bpm, and the stress score drops "
              f"{-eff['Stress score (1-100, higher = calmer)']['effect']:.1f} points (it partly scores sleep itself). "
              f"Short nights also come with {eff['Steps']['effect']:+.0%} steps: late, busy days")
    fig.subplots_adjust(wspace=0.35, bottom=0.1)
    save(fig, "a5_short_sleep_effects")

    # day-status validation
    dv = pd.read_csv(PROCESSED / "day_status_validation.csv").set_index("day_status")
    order = ["Normal", "Short night", "Raised resting heart rate", "Raised heart rate + short night"]
    dv = dv.loc[order]
    rr = vv.assign(raised=((vv["day_status"].str.startswith("Raised")).astype(float)
                           .where(vv["rhr_z"].notna())))
    eff_r = {"tired": within_effect(rr, "raised", "tired", rng), "stress": within_effect(rr, "raised", "stress_score", rng)}
    S["raised_rhr_effects"] = {k: {kk: r4(x_) if isinstance(x_, float) else x_ for kk, x_ in e.items()}
                               for k, e in eff_r.items()}
    S["day_status_validation"] = dv.round(4).reset_index().to_dict("records")
    S["day_status_counts"] = d["day_status"].value_counts().to_dict()
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.2))
    labels = ["Normal", "Short night", "Raised\nresting HR", "Raised HR +\nshort night"]
    cols = [GREY, BLUE_L, BLUE_L, ORANGE]
    vals = dv["tired_share"].values
    axes[0].bar(range(4), vals, color=cols, width=0.6)
    for i, val_ in enumerate(vals):
        axes[0].text(i, val_ + 0.01, f"{val_:.0%}", ha="center", va="bottom", fontsize=8.5, color=INK2)
    axes[0].yaxis.set_major_formatter(PCT)
    axes[0].set_ylim(0, vals.max() * 1.25)
    axes[0].set_title("Report feeling tired (check-in days)", fontsize=10, loc="left")
    vals = dv["stress_score"].values
    axes[1].scatter(range(4), vals, color=cols, s=70, zorder=3)
    for i, val_ in enumerate(vals):
        axes[1].text(i, val_ + 0.35, f"{val_:.1f}", ha="center", va="bottom", fontsize=8.5, color=INK2)
    axes[1].set_ylim(vals.min() - 2, vals.max() + 1.5)
    axes[1].set_xlim(-0.5, 3.5)
    axes[1].set_title("Fitbit stress score, average (higher = calmer)", fontsize=10, loc="left")
    for ax in axes:
        ax.set_xticks(range(4), labels, fontsize=8.5)
        ax.grid(axis="x", visible=False)
    suptitled(fig, "A raised resting heart rate on its own isn't felt; together with a short night it is",
              f"Valid days by day status (check-in days: tired share; stress-score days: average). Within the same "
              f"person, a raised resting HR shifts 'tired' by {eff_r['tired']['effect'] * 100:+.1f} points "
              f"(95% CI {eff_r['tired']['low'] * 100:+.0f} to {eff_r['tired']['high'] * 100:+.0f}). Treat it as a "
              "signal to watch, not a diagnosis")
    fig.subplots_adjust(wspace=0.25)
    save(fig, "a6_day_status")

    # hourly: when the band comes off, and the weekend shift
    hv = h[h["valid_day"] == 1]
    wear_h = hv.groupby("hour")["worn"].mean()
    steps_h = hv[hv["worn"] == 1].groupby(["weekend", "hour"])["steps"].mean().unstack(0)
    night = wear_h.loc[[0, 1, 2, 3, 4, 5]].mean()
    day = wear_h.loc[list(range(9, 21))].mean()
    S["hourly"] = {"wear_share_night_0_6": r4(night), "wear_share_day_9_21": r4(day),
                   "lowest_wear_hour": int(wear_h.idxmin()), "lowest_wear_share": r4(wear_h.min()),
                   "weekday_peak_hour": int(steps_h[0].idxmax()), "weekend_peak_hour": int(steps_h[1].idxmax()),
                   "steps_weekday_mean": r4(v.loc[v["weekend"] == 0, "steps_valid"].mean()),
                   "steps_weekend_mean": r4(v.loc[v["weekend"] == 1, "steps_valid"].mean()),
                   "sleep_tracked_share_valid_days": r4(v["sleep_ok"].notna().mean())}
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.3))
    axes[0].bar(wear_h.index, wear_h.values, color=[BLUE_L if hh < 6 or hh > 21 else BLUE for hh in wear_h.index],
                width=0.75)
    axes[0].set_ylim(0.75, 1.0)
    axes[0].yaxis.set_major_formatter(PCT)
    axes[0].set_xticks(range(0, 24, 3))
    axes[0].set_xlabel("Hour of day")
    axes[0].set_title("Share of valid days with heart-rate signal in that hour", fontsize=9.5, loc="left")
    for wkd, c, lab in [(0, BLUE, "Weekday"), (1, ORANGE, "Weekend")]:
        axes[1].plot(steps_h.index, steps_h[wkd], color=c, linewidth=2)
        hh = int(steps_h[wkd].idxmax())
        axes[1].text(hh, steps_h[wkd].max() + 25, lab, color=c, fontsize=9, ha="center")
    axes[1].set_xticks(range(0, 24, 3))
    axes[1].set_xlabel("Hour of day")
    axes[1].set_title("Average steps per worn hour", fontsize=9.5, loc="left")
    axes[1].set_ylim(0, steps_h.max().max() * 1.15)
    for ax in axes:
        ax.grid(axis="x", visible=False)
    suptitled(fig, f"The band comes off at night: {night:.0%} night-time wear vs {day:.0%} by day",
              f"Even on valid days, the small hours are when people take it off (likely to charge it), which is why "
              f"sleep is tracked on only {v['sleep_ok'].notna().mean():.0%} of valid days. Weekends add "
              f"{S['hourly']['steps_weekend_mean'] / S['hourly']['steps_weekday_mean'] - 1:.0%} more steps and move "
              f"the busiest hour from {steps_h[0].idxmax():.0f}:00 to {steps_h[1].idxmax():.0f}:00")
    fig.subplots_adjust(wspace=0.22)
    save(fig, "a7_hourly_patterns")

    # fading-risk model
    fm = pd.read_csv(PROCESSED / "fading_model_scores.csv")
    fc = pd.read_csv(PROCESSED / "fading_model_coefficients.csv")
    ft = pd.read_csv(PROCESSED / "fading_tier_validation.csv")
    S["fading_model_scores"] = fm.round(4).to_dict("records")
    S["fading_model_coefficients"] = fc.round(4).to_dict("records")
    S["fading_tier_validation"] = ft.round(4).to_dict("records")
    sel = fm[fm["selected"]].iloc[0]
    rule = fm[fm["model"].str.contains("rule")].iloc[0]
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    order = fc[~fc["feature"].str.contains("missing")].sort_values("coef_per_sd")
    nice = {"hours_worn_last7": "Hours worn per day, last 7 days", "ema_last7": "Mood check-ins answered, last 7 days",
            "hours_worn": "Hours worn today", "valid_last14": "Valid days, last 14", "valid_last7": "Valid days, last 7",
            "sleep_tracked_last7": "Nights tracked, last 7", "steps_vs_baseline": "Steps vs own baseline",
            "weekend": "Weekend", "study_day": "Study day", "steps_valid": "Steps today"}
    cols = [GREEN if c < -0.15 else (ORANGE if c > 0.15 else GREY) for c in order["coef_per_sd"]]
    ax.barh([nice.get(f_, f_) for f_ in order["feature"]], order["coef_per_sd"], color=cols, height=0.6)
    ax.axvline(0, color=INK2, linewidth=1)
    ax.set_xlabel("Change in log-odds of fading per standard deviation (logistic regression)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8.5)
    titled(ax, "Fewer hours on the wrist and skipped mood check-ins come before someone fades",
           f"Target: worn today, but worn on {3} or fewer of the next 7 days ({sel['fades']:.0f} cases, "
           f"{sel['participants']:.0f} people). Held-out-participant AUC {sel['auc']:.2f} (95% CI {sel['auc_low']:.2f}-"
           f"{sel['auc_high']:.2f}) vs {rule['auc']:.2f} for 'valid days last week' alone; the top 10% of scores "
           f"hold {sel['top_decile_share_of_fades']:.0%} of fades (rule: {rule['top_decile_share_of_fades']:.0%})")
    save(fig, "a8_fading_drivers")

    # supporting: who sticks with it
    per = sv["personality"].set_index("participant")
    x = pt.set_index("participant").join(per[["extraversion", "agreeableness", "conscientiousness", "stability",
                                              "intellect"]])
    corr = {}
    for c in ["extraversion", "agreeableness", "conscientiousness", "stability", "intellect"]:
        mm = x[["adherence", c]].dropna()
        r = stats.spearmanr(mm["adherence"], mm[c])
        corr[c] = {"rho": r4(r.statistic), "p": r4(r.pvalue), "n": int(len(mm))}
    S["adherence_vs_personality"] = corr
    resp = set().union(*[set(sv[k]["participant"].dropna()) for k in sv])
    x["answered_surveys"] = x.index.isin(resp)
    S["adherence_by_survey_response"] = x.groupby("answered_surveys")["adherence"].agg(["mean", "size"]).round(4) \
        .reset_index().to_dict("records")
    S["adherence_by_age"] = x.groupby("age")["adherence"].agg(["mean", "size"]).round(4).reset_index().to_dict("records")
    S["adherence_by_gender"] = x.groupby("gender")["adherence"].agg(["mean", "size"]).round(4).reset_index() \
        .to_dict("records")
    S["activity_bands_valid_days"] = (v["activity_band"].value_counts(normalize=True).round(4).to_dict())
    S["share_valid_days_10k"] = r4((v["steps_valid"] >= 10000).mean())

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: S[k] for k in ["headline", "engagement", "resting_hr", "short_sleep_effects", "hourly",
                                        "raised_rhr_effects", "adherence_vs_personality",
                                        "adherence_by_survey_response"]}, indent=1, default=str))


if __name__ == "__main__":
    main()
