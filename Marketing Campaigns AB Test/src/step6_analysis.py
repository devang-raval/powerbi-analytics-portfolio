"""Charts and statistics behind reports/analysis_findings.md."""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from config import ADS_BANDS, CHARTS, INTERIM, PROCESSED, ROOT

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left"})
PCT = PercentFormatter(1, decimals=0)
PCT1 = PercentFormatter(1, decimals=1)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def titled(ax, title, sub):
    ax.set_title(title, pad=22)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return None if pd.isna(x) else round(float(x), 4)


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return c - h, c + h


def main():
    S = {}
    # A/B test
    ab = pd.read_csv(PROCESSED / "ab_summary.csv").iloc[0]
    S["ab"] = {k: (r4(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for k, v in ab.items()}

    # headline
    fig, ax = plt.subplots(figsize=(8.5, 2.8))
    rows = [("PSA (control)", ab["conv_psa"], ab["users_psa"], GREY), ("Ad", ab["conv_ad"], ab["users_ad"], BLUE)]
    for i, (lab, k, n, col) in enumerate(rows):
        lo, hi = wilson(k, n)
        ax.barh(i, k / n, color=col, height=0.55)
        ax.errorbar(k / n, i, xerr=[[k / n - lo], [hi - k / n]], fmt="none", ecolor=INK, capsize=4)
        ax.text(hi + 0.0006, i, f"{k / n:.2%}  ({int(k):,} of {int(n):,})", va="center", fontsize=9, color=INK2)
    ax.set_yticks([0, 1], [r[0] for r in rows])
    ax.xaxis.set_major_formatter(PCT1)
    ax.set_xlim(0, 0.036)
    ax.set_xlabel("Conversion rate (95% interval)")
    ax.grid(axis="y", visible=False)
    ptxt = "p < 0.001" if ab["p_value"] < 0.001 else f"p = {ab['p_value']:.3f}"
    titled(ax, f"The ad lifts conversion by {ab['rel_lift']:.0%}: {int(round(ab['incremental_conv_in_test'])):,} "
               "extra conversions in the test",
           f"{ptxt}; still {ab['rel_lift_adjusted']:.0%} after matching the control's day and "
           f"exposure mix to the ad group. Smallest lift this split could detect: {ab['mde_rel']:.0%}")
    save(fig, "a1_ab_headline")

    # exposure bands
    eb = pd.read_csv(PROCESSED / "ab_lift_by_exposure.csv")
    order = [b[2] for b in ADS_BANDS]
    eb = eb.set_index("ads_band").reindex(order).reset_index()
    S["ab_by_exposure"] = eb.round(5).to_dict("records")
    mid = eb[eb["ads_band"].isin(["21-50", "51-100", "101-200"])]
    S["ab_mid_exposure_share_incremental"] = r4(mid["share_of_incremental"].sum())
    S["ab_mid_exposure_share_users"] = r4(mid["users_ad"].sum() / eb["users_ad"].sum())
    low = eb[eb["ads_band"].isin(["1", "2-5", "6-10", "11-20"])]
    S["ab_low_exposure_share_users"] = r4(low["users_ad"].sum() / eb["users_ad"].sum())
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    x = np.arange(len(eb))
    ax.bar(x - 0.2, eb["p_psa"], width=0.4, color=GREY, label="PSA (control)")
    ax.bar(x + 0.2, eb["p_ad"], width=0.4, color=BLUE, label="Ad")
    for i, r in eb.iterrows():
        sig = r["p_value"] < 0.05
        ax.text(i, max(r["p_ad"], r["p_psa"]) + 0.006, f"{r['rel_lift']:+.0%}" + ("" if sig else "\n(ns)"),
                ha="center", fontsize=8, color=INK if sig else GREY)
    ax.set_xticks(x, eb["ads_band"])
    ax.set_xlabel("Impressions the user saw during the test")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, eb[["p_ad", "p_psa"]].max().max() * 1.3)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Practically all of the ad's effect comes from users who saw it 21-200 times",
           f"Conversion by exposure band. That band is {S['ab_mid_exposure_share_users']:.0%} of ad users but "
           "accounts for all the extra conversions; under 20 impressions, no difference (ns = not significant)")
    save(fig, "a2_ab_exposure")

    # day of week
    dd = pd.read_csv(PROCESSED / "ab_lift_by_day.csv").set_index("most_ads_day").reindex(DAYS).reset_index()
    S["ab_by_day"] = dd.round(5).to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    rel_lo = dd["ci_low"] / dd["p_psa"]
    rel_hi = dd["ci_high"] / dd["p_psa"]
    cols = [BLUE if p < 0.05 else GREY for p in dd["p_value"]]
    ax.bar(dd["most_ads_day"].str[:3], dd["rel_lift"], color=cols, width=0.6)
    ax.errorbar(dd["most_ads_day"].str[:3], dd["rel_lift"], yerr=[dd["rel_lift"] - rel_lo, rel_hi - dd["rel_lift"]],
                fmt="none", ecolor=INK2, capsize=3)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.axhline(ab["rel_lift"], color=ORANGE, linestyle="--", linewidth=1)
    ax.text(6.4, ab["rel_lift"] + 0.03, "overall", color=ORANGE, fontsize=8.5, ha="right")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Day the user saw the most ads")
    ax.grid(axis="x", visible=False)
    nsig = int((dd["p_value"] < 0.05).sum())
    best = dd.loc[dd["rel_lift"].idxmax()]
    titled(ax, f"The ad works on {nsig} of 7 days; {best['most_ads_day']} shows the biggest lift ({best['rel_lift']:+.0%})",
           "Relative lift by busiest ad day, with 95% intervals. Grey = not significant (the PSA group is small, "
           "so single days are noisy)")
    save(fig, "a3_ab_by_day")

    # Bank
    b = pd.read_pickle(INTERIM / "bank_labelled.pkl")
    mon = b.groupby("year_month").agg(calls=("call_id", "size"), rate=("subscribed", "mean"),
                                      euribor=("euribor3m", "mean")).reset_index()
    per = b.groupby("period").agg(calls=("call_id", "size"), subscribed=("subscribed", "sum"),
                                  rate=("subscribed", "mean"), months=("year_month", "nunique"))
    per["calls_per_month"] = per["calls"] / per["months"]
    per["subs_per_month"] = per["subscribed"] / per["months"]
    S["bank_headline"] = {"calls": int(len(b)), "subscribed": int(b["subscribed"].sum()),
                          "rate": r4(b["subscribed"].mean()), "first_month": mon["year_month"].min(),
                          "last_month": mon["year_month"].max()}
    S["bank_periods"] = per.round(4).reset_index().to_dict("records")
    S["bank_monthly"] = mon.round(4).to_dict("records")
    S["corr_rate_euribor_monthly"] = r4(mon[["rate", "euribor"]].corr().iloc[0, 1])
    pm, pt = per.loc["Mass calling (May 08 - May 09)"], per.loc["Targeted (Jun 09 - Nov 10)"]
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 4.6), sharex=True, gridspec_kw={"hspace": 0.3})
    xx = np.arange(len(mon))
    split = (mon["year_month"] <= "2009-05").sum() - 0.5
    axes[0].bar(xx, mon["calls"], color=[GREY if m <= "2009-05" else BLUE for m in mon["year_month"]])
    axes[0].set_ylabel("Calls")
    axes[1].plot(xx, mon["rate"], color=INK2, marker="o", markersize=3)
    axes[1].yaxis.set_major_formatter(PCT)
    axes[1].set_ylabel("Subscribed")
    for a_ in axes:
        a_.axvline(split, color=ORANGE, linestyle="--", linewidth=1)
        a_.grid(axis="x", visible=False)
    axes[1].set_xticks(xx[::2], mon["year_month"].iloc[::2], rotation=45, fontsize=8)
    titled(axes[0], f"The bank cut calls by {pm['calls_per_month'] / pt['calls_per_month']:.0f}x and the hit rate "
                    f"went from {pm['rate']:.0%} to {pt['rate']:.0%}",
           f"Calls and subscription rate by month. Monthly subscriptions fell from {pm['subs_per_month']:.0f} to "
           f"{pt['subs_per_month']:.0f}: better targeting, far less volume")
    save(fig, "a4_bank_timeline")

    # diminishing returns + cap policy
    hz = pd.read_csv(PROCESSED / "call_attempt_conversion.csv")
    pol = pd.read_csv(PROCESSED / "call_cap_policy.csv")
    h = hz[hz["period"] == "All calls"].head(10)
    S["attempt_conversion"] = h.round(4).to_dict("records")
    S["cap_policy"] = pol.round(4).to_dict("records")
    c3 = pol[(pol["period"] == "Mass calling (May 08 - May 09)") & (pol["max_calls"] == 3)].iloc[0]
    c3t = pol[(pol["period"] == "Targeted (Jun 09 - Nov 10)") & (pol["max_calls"] == 3)].iloc[0]
    S["cap3_mass"] = {k: r4(c3[k]) for k in ["calls_saved_share", "subscriptions_lost_share", "kept_low", "kept_high"]}
    S["cap3_targeted"] = {k: r4(c3t[k]) for k in ["calls_saved_share", "subscriptions_lost_share"]}
    S["calls_per_extra_sale_beyond_3"] = {}
    for per, t in pol.groupby("period"):
        t = t.set_index("max_calls")
        a3, full = t.loc[3], t.loc[t.index.max()]
        S["calls_per_extra_sale_beyond_3"][per] = r4((full["calls_made"] - a3["calls_made"])
                                                     / (full["subscriptions_kept"] - a3["subscriptions_kept"]))
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    ax.bar(h["attempt"], h["conversion_on_this_call"], color=[BLUE] * 3 + [ORANGE] * (len(h) - 3), width=0.6)
    for _, r in h.iterrows():
        ax.text(r["attempt"], r["conversion_on_this_call"] + 0.002, f"{r['conversion_on_this_call']:.1%}",
                ha="center", fontsize=8, color=INK2)
    ax.set_xticks(h["attempt"])
    ax.set_ylim(0, h["conversion_on_this_call"].max() * 1.18)
    ax.set_xlabel("Call number within the campaign")
    ax.set_ylabel("Subscribed on this call")
    ax.yaxis.set_major_formatter(PCT)
    ax.grid(axis="x", visible=False)
    titled(ax, f"Capping at 3 calls would have saved {c3['calls_saved_share']:.0%} of calls for "
               f"{c3['subscriptions_lost_share']:.0%} of sales",
           f"Conversion on the k-th call, among customers still being called. Mass-calling period; 80% range for "
           f"sales kept {c3['kept_low']:.0%}-{c3['kept_high']:.0%}")
    save(fig, "a5_call_returns")

    # drivers
    orr = pd.read_csv(PROCESSED / "subscription_odds_ratios.csv")
    S["odds_ratios"] = orr.round(4).to_dict("records")
    nice = {"default_yes or unknown": "Default status unknown", "prev_outcome_Said no last time": "Said no last time",
            "euribor_pct": "Each +1 pt Euribor", "calls_this_campaign": "Each extra call this campaign",
            "has_any_loan": "Has a housing or personal loan", "age_band_45-54": "Age 45-54",
            "age_band_25-34": "Age 25-34", "student_or_retired": "Student or retired",
            "contact_cellular": "Reached on mobile", "age_band_55-64": "Age 55-64", "age_band_18-24": "Age 18-24",
            "age_band_65+": "Age 65+", "prev_outcome_Said yes last time": "Said yes last time"}
    o = orr.assign(label=orr["feature"].map(nice).fillna(orr["feature"]))
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    y = np.arange(len(o))
    sig = o["p_value"] < 0.05
    ax.errorbar(o["odds_ratio"], y, xerr=[o["odds_ratio"] - o["ci_low"], o["ci_high"] - o["odds_ratio"]], fmt="none",
                ecolor=INK2, elinewidth=1, capsize=2)
    ax.scatter(o["odds_ratio"], y, color=np.where(~sig, GREY, np.where(o["odds_ratio"] > 1, BLUE, ORANGE)), s=45,
               zorder=3)
    ax.axvline(1, color=INK2, linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 4, 8], ["0.5x", "1x", "2x", "4x", "8x"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks(y, o["label"])
    ax.grid(axis="y", visible=False)
    yes = orr.loc[orr["feature"] == "prev_outcome_Said yes last time", "odds_ratio"].iloc[0]
    titled(ax, f"A past 'yes' is worth {yes:.1f}x the odds; every extra call and every point of Euribor cost",
           "Odds of subscribing, each factor holding the others constant (logistic regression, 95% CI). "
           "Baseline: age 35-44, landline, never contacted")
    save(fig, "a6_drivers")

    # model gains and forecast check
    sc = pd.read_csv(PROCESSED / "lead_model_scores.csv")
    gains = pd.read_csv(PROCESSED / "lead_gains_curve.csv")
    S["lead_models"] = sc.round(4).to_dict("records")
    sel = sc[sc["selected"]].iloc[0]
    g = gains[gains["model"] == sel["model"]]
    at30 = g.iloc[(g["share_called"] - 0.3).abs().argmin()]["share_of_subscribers"]
    S["gains_at_30pct"] = r4(at30)
    tiers = pd.read_csv(PROCESSED / "lead_tier_validation.csv")
    S["lead_tiers"] = tiers.round(4).to_dict("records")
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    ax.plot(g["share_called"], g["share_of_subscribers"], color=BLUE, linewidth=2, label=sel["model"])
    ge = gains[gains["model"] == "Gradient boosting (customer + economy)"]
    ax.plot(ge["share_called"], ge["share_of_subscribers"], color=GREY, linewidth=1.4,
            label="Gradient boosting (customer + economy)")
    ax.plot([0, 1], [0, 1], color=GREY, linestyle="--", linewidth=1)
    ax.scatter([0.3], [at30], color=BLUE, zorder=3)
    ax.text(0.32, at30 - 0.07, f"Top 30% of the list -> {at30:.0%} of subscribers", fontsize=8.5, color=INK2)
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Share of the call list, best leads first")
    ax.set_ylabel("Share of subscribers reached")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    titled(ax, f"Trained on 2008-09 calls, the score still ranks 2009-10 leads (AUC {sel['auc']:.2f}), and the "
               "economy adds nothing",
           f"Out-of-time test on {int(sel['test_rows']):,} calls, Jun 2009 - Nov 2010. A random 5-fold check would "
           f"have said {sel['auc_random_cv_all_periods']:.2f}: too rosy")
    save(fig, "a7_lead_gains")

    fc = pd.read_csv(PROCESSED / "fact_bank_forecast_check.csv")
    S["forecast_check"] = fc.round(4).to_dict("records")
    S["forecast_summary"] = {"raw_total_error_after": r4(sel["raw_total_error_after"]),
                             "recal_total_error_after": r4(sel["recal_total_error_after"]),
                             "recal_monthly_mape_after": r4(sel["recal_monthly_mape_after"]),
                             "logit_shift": r4(sel["recal_logit_shift"])}
    fig, ax = plt.subplots(figsize=(8.5, 3.3))
    xx = np.arange(len(fc))
    ax.bar(xx, fc["actual"], color="#e4e3df", width=0.7, label="Actual subscriptions")
    ax.plot(xx, fc["expected_raw"], color=GREY, marker="o", markersize=3, linewidth=1.4, label="Model as trained")
    ax.plot(xx, fc["expected_recalibrated"], color=BLUE, marker="o", markersize=3, linewidth=2,
            label="Re-levelled on Jun-Aug 2009")
    ax.axvspan(-0.5, 2.5, color=ORANGE, alpha=0.08, linewidth=0)
    ax.set_xticks(xx, fc["year_month"], rotation=45, fontsize=8)
    ax.set_ylabel("Subscriptions")
    ax.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3)
    ax.grid(axis="x", visible=False)
    titled(ax, f"Re-levelling on three months cut the forecast error from {abs(sel['raw_total_error_after']):.0%} "
               f"to {abs(sel['recal_total_error_after']):.0%}",
           "Monthly subscriptions: actual vs expected from the lead scores. Shaded = months used to re-level "
           "(rank kept, only the base rate shifted)")
    save(fig, "a8_forecast_check")

    # duration: why it's excluded
    S["duration"] = {"median_sec_subscribed": r4(b.loc[b.subscribed == 1, "duration"].median()),
                     "median_sec_not": r4(b.loc[b.subscribed == 0, "duration"].median()),
                     "rate_under_2min": r4(b.loc[b.duration < 120, "subscribed"].mean()),
                     "rate_over_10min": r4(b.loc[b.duration > 600, "subscribed"].mean())}
    S["by_contact"] = b.groupby("contact")["subscribed"].mean().round(4).to_dict()
    S["by_prev_outcome"] = b.groupby("prev_outcome")["subscribed"].mean().round(4).to_dict()
    S["by_job"] = b.groupby("job")["subscribed"].mean().round(4).sort_values().to_dict()
    S["chi2_p_job"] = float(f"{stats.chi2_contingency(pd.crosstab(b['job'], b['subscribed']))[1]:.3g}")

    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(S)} stat blocks and {len(list(CHARTS.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
