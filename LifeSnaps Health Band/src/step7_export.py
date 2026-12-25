"""Write the tables that Power BI loads. The original participant hashes are not exported."""
import numpy as np
import pandas as pd

from config import COORDINATORS, INTERIM, PROCESSED

STATUS_SORT = {"Raised heart rate + short night": 1, "Raised resting heart rate": 2, "Short night": 3, "Normal": 4,
               "No baseline yet": 5, "Not worn": 6}
BAND_SORT = {"Sedentary (<5k)": 1, "Low active (5-7.5k)": 2, "Somewhat active (7.5-10k)": 3, "Active (10k+)": 4,
             "Not a valid day": 5}
TIER_SORT = {"High": 1, "Medium": 2, "Low": 3, "Not scored": 4}
ENG_SORT = {"Consistent (80%+ of days)": 1, "Partial (50-80%)": 2, "Low (under 50%)": 3, "Never wore it": 4}


def main():
    L = pd.read_pickle(INTERIM / "labelled.pkl")
    d, pt, h, sv = L["days"], L["participants"], L["hourly"], L["surveys"]

    fd = d[["participant", "date", "study_day", "study_week", "in_window", "weekday", "weekend", "valid_day",
            "hours_worn", "steps_valid", "calories_valid", "distance_valid", "sedentary_minutes_valid",
            "lightly_active_minutes_valid", "moderately_active_minutes_valid", "very_active_minutes_valid",
            "resting_hr_valid", "rhr_baseline", "rhr_dev", "rhr_z", "steps_baseline", "sleep_ok", "sleep_baseline",
            "short_sleep", "sleep_efficiency", "stress_score", "spo2", "rmssd", "nightly_temperature",
            "ema_answered", "TIRED", "TENSE/ANXIOUS", "RESTED/RELAXED", "HAPPY", "SAD", "ALERT", "NEUTRAL",
            "day_status", "activity_band", "valid_last7", "days_since_valid", "fading_risk", "fading_tier",
            "fading_score_source", "fading_next7"]].rename(columns={
        "steps_valid": "steps", "calories_valid": "calories", "distance_valid": "distance_m",
        "sedentary_minutes_valid": "sedentary_minutes", "lightly_active_minutes_valid": "light_minutes",
        "moderately_active_minutes_valid": "moderate_minutes", "very_active_minutes_valid": "vigorous_minutes",
        "resting_hr_valid": "resting_hr", "sleep_ok": "sleep_hours", "TIRED": "felt_tired",
        "TENSE/ANXIOUS": "felt_tense", "RESTED/RELAXED": "felt_rested", "HAPPY": "felt_happy", "SAD": "felt_sad",
        "ALERT": "felt_alert", "NEUTRAL": "felt_neutral"}).copy()
    fd["ema_answered"] = fd["ema_answered"].fillna(0).astype(int)
    fd["date"] = fd["date"].dt.date
    fd["days_since_valid"] = fd["days_since_valid"].where(fd["days_since_valid"] < 10_000)
    fd["day_status_sort"] = fd["day_status"].map(STATUS_SORT)
    fd["activity_band_sort"] = fd["activity_band"].map(BAND_SORT)
    fd["fading_tier_sort"] = fd["fading_tier"].map(TIER_SORT)
    for c in ["rhr_baseline", "rhr_dev", "rhr_z", "steps_baseline", "sleep_hours", "sleep_baseline", "fading_risk",
              "resting_hr", "nightly_temperature", "hours_worn"]:
        fd[c] = fd[c].round(3)

    fh = h[["participant", "date", "hour", "weekend", "valid_day", "worn", "steps", "bpm", "calories"]].copy()
    fh["date"] = fh["date"].dt.date
    fh["hour"] = fh["hour"].astype(int)
    fh["bpm"] = fh["bpm"].round(1)

    rows = []
    for k, s in sv.items():
        num = [c for c in s.columns if c not in ("user_id", "type", "submitdate", "participant", "gender")
               and pd.api.types.is_numeric_dtype(s[c])]
        long = s.melt(id_vars=["participant", "submitdate"], value_vars=num, var_name="measure", value_name="score")
        long.insert(2, "survey", k)
        rows.append(long)
    fs = pd.concat(rows, ignore_index=True).dropna(subset=["participant", "score"])
    fs["submitdate"] = fs["submitdate"].dt.date
    fs["score"] = fs["score"].round(3)
    ttm = sv["ttm"].sort_values("submitdate").groupby("participant")["stage"].last()

    dp = pt[["participant", "round", "first_valid_day", "late_start_days", "age", "gender", "bmi_band", "valid_days",
             "adherence", "last_valid_day", "dropped_out", "week1_valid_days", "week8_valid_days",
             "median_hours_worn", "ema_days", "median_steps", "median_rhr", "median_sleep",
             "engagement_tier"]].copy()
    dp["first_valid_day"] = pd.to_datetime(dp["first_valid_day"]).dt.date
    dp["engagement_tier_sort"] = dp["engagement_tier"].map(ENG_SORT)
    dp["participant_upn"] = dp["participant"].str.lower() + "@example.com"
    dp["coordinator_upn"] = [COORDINATORS[i % len(COORDINATORS)] for i in range(len(dp))]
    per = sv["personality"].set_index("participant")
    for c in ["extraversion", "agreeableness", "conscientiousness", "stability", "intellect"]:
        dp[c] = dp["participant"].map(per[c])
    dp["stai_first"] = dp["participant"].map(sv["stai"].sort_values("submitdate").groupby("participant")["stai_stress"]
                                             .first())
    dp["exercise_stage_latest"] = dp["participant"].map(ttm).fillna("Not answered")
    for c in ["adherence", "median_hours_worn", "median_rhr", "median_sleep"]:
        dp[c] = dp[c].round(4)

    out = {"fact_day": fd, "fact_hour": fh, "fact_survey": fs, "dim_participant": dp}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<16} {len(df):>8,} rows")
    assert dp["participant"].is_unique and set(fd["participant"]) <= set(dp["participant"])
    assert set(fh["participant"]) <= set(dp["participant"]) and set(fs["participant"]) <= set(dp["participant"])
    assert fd[["day_status_sort", "activity_band_sort", "fading_tier_sort"]].notna().all().all()
    assert dp["engagement_tier_sort"].notna().all()
    assert not any(c in df.columns for df in out.values() for c in ["id", "user_id"])
    assert not fd.duplicated(["participant", "date"]).any() and not fh.duplicated(["participant", "date", "hour"]).any()


if __name__ == "__main__":
    main()
