"""Two forecasts: how wear drops over an 8-week study, and next-day resting heart rate.

The wear curve is fitted on Round 1 and tested on Round 2.
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

from config import INTERIM, PROCESSED, RANDOM_STATE, WINDOW_DAYS

warnings.filterwarnings("ignore")
MODELS = ["Flat week-1 rate", "Round 1 curve (7-day smoothed)", "Linear decay", "Logistic on log(day) + weekend"]
BOOT = 1000
COHORT = 100


def fit_predict(name, train, days, weekend):
    """Predicted share of people wearing the band on each day."""
    if name == "Flat week-1 rate":
        return np.repeat(train.loc[train["study_day"] <= 7, "valid_day"].mean(), len(days))
    if name == "Round 1 curve (7-day smoothed)":
        cur = train.groupby("study_day")["valid_day"].mean().reindex(range(1, WINDOW_DAYS + 1))
        cur = cur.rolling(7, center=True, min_periods=1).mean()
        return cur.reindex(days).values
    if name == "Linear decay":
        m = sm.OLS(train["valid_day"], sm.add_constant(train["study_day"].astype(float))).fit()
        return m.params["const"] + m.params["study_day"] * np.asarray(days, float)
    if name == "Logistic on log(day) + weekend":
        X = pd.DataFrame({"const": 1.0, "logday": np.log(train["study_day"]), "weekend": train["weekend"]})
        m = sm.GLM(train["valid_day"], X, family=sm.families.Binomial()).fit()
        Xf = pd.DataFrame({"const": 1.0, "logday": np.log(np.asarray(days, float)), "weekend": weekend})
        return m.predict(Xf).values
    raise ValueError(name)


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    days = f["days"]
    w = days[days["in_window"] == 1]
    r1, r2 = w[w["round"].str.startswith("Round 1")], w[w["round"].str.startswith("Round 2")]

    # engagement curve
    act = r2.groupby("study_day").agg(actual=("valid_day", "mean"), weekend=("weekend", "mean")).reset_index()
    rows, curves = [], []
    for name in MODELS:
        p = np.clip(fit_predict(name, r1, act["study_day"], (act["weekend"] > 0.5).astype(int)), 0, 1)
        err = act["actual"] - p
        per_person_actual = r2.groupby("participant")["valid_day"].sum().mean()
        rows.append({"model": name, "mae_daily_share": np.abs(err).mean(), "bias_daily_share": -err.mean(),
                     "predicted_valid_days_per_person": p.sum(), "actual_valid_days_per_person": per_person_actual,
                     "error_valid_days_pct": p.sum() / per_person_actual - 1})
        curves.append(pd.DataFrame({"model": name, "study_day": act["study_day"], "predicted": p,
                                    "actual_round2": act["actual"]}))
    sc = pd.DataFrame(rows).sort_values("mae_daily_share").reset_index(drop=True)
    best = sc.iloc[0]["model"]
    sc["selected"] = sc["model"] == best
    print(sc.round(4).to_string(index=False))

    # planning forecast: refit on both rounds, bootstrap for the range
    rng = np.random.default_rng(RANDOM_STATE)
    sd = np.arange(1, WINDOW_DAYS + 1)
    wk = np.tile([0, 0, 0, 0, 0, 1, 1], 8)[:WINDOW_DAYS]   # a study that starts on a Monday
    point = np.clip(fit_predict(best, w, sd, wk), 0, 1)
    people = w["participant"].unique()
    byp = {p: g for p, g in w.groupby("participant")}
    sims = np.empty((BOOT, WINDOW_DAYS))
    for b in range(BOOT):
        pick = rng.choice(people, len(people), replace=True)
        tr = pd.concat([byp[p] for p in pick], ignore_index=True)
        sims[b] = np.clip(fit_predict(best, tr, sd, wk), 0, 1)
    plan = pd.DataFrame({"study_day": sd, "study_week": (sd - 1) // 7 + 1, "weekend": wk,
                         "expected_share_wearing": point, "low": np.quantile(sims, 0.1, axis=0),
                         "high": np.quantile(sims, 0.9, axis=0)})
    plan["expected_participants_wearing"] = plan["expected_share_wearing"] * COHORT
    tot = sims.sum(axis=1) * COHORT
    summary = pd.DataFrame([{
        "model": best, "cohort": COHORT, "days": WINDOW_DAYS,
        "expected_valid_participant_days": point.sum() * COHORT,
        "low": np.quantile(tot, 0.1), "high": np.quantile(tot, 0.9),
        "max_possible": COHORT * WINDOW_DAYS,
        "week1_share": point[:7].mean(), "week8_share": point[49:56].mean(),
        "week8_low": np.quantile(sims[:, 49:56].mean(axis=1), 0.1),
        "week8_high": np.quantile(sims[:, 49:56].mean(axis=1), 0.9)}])
    print(summary.round(3).to_string(index=False))

    # next-day resting heart rate
    d = days.sort_values(["participant", "date"]).copy()
    g = d.groupby("participant")["resting_hr_valid"]
    d["ewma"] = g.transform(lambda s: s.shift(1).ewm(alpha=0.3, ignore_na=True).mean())
    d["last_value"] = g.transform(lambda s: s.shift(1).ffill(limit=3))
    ev = d[d["resting_hr_valid"].notna() & d["rhr_baseline"].notna() & d["ewma"].notna()
           & d["last_value"].notna()].copy()
    # population average = mean of all other participants
    tot_sum = d.groupby("participant")["resting_hr_valid"].agg(["sum", "count"])
    all_s, all_n = tot_sum["sum"].sum(), tot_sum["count"].sum()
    ev["population"] = ev["participant"].map((all_s - tot_sum["sum"]) / (all_n - tot_sum["count"]))
    rr = []
    for name, col in [("Population average", "population"), ("Yesterday's value", "last_value"),
                      ("Exponentially weighted (alpha 0.3)", "ewma"), ("Personal 28-day baseline", "rhr_baseline")]:
        e = ev["resting_hr_valid"] - ev[col]
        rr.append({"model": name, "mae_bpm": e.abs().mean(), "within_3_bpm": (e.abs() <= 3).mean(),
                   "bias_bpm": -e.mean(), "days": len(ev), "participants": ev["participant"].nunique()})
    rhr = pd.DataFrame(rr).sort_values("mae_bpm").reset_index(drop=True)
    print(rhr.round(3).to_string(index=False))

    sc.to_csv(PROCESSED / "engagement_forecast_scores.csv", index=False)
    pd.concat(curves).to_csv(PROCESSED / "engagement_backtest_curves.csv", index=False)
    plan.to_csv(PROCESSED / "fact_engagement_forecast.csv", index=False)
    summary.to_csv(PROCESSED / "engagement_forecast_summary.csv", index=False)
    rhr.to_csv(PROCESSED / "rhr_forecast_scores.csv", index=False)


if __name__ == "__main__":
    main()
