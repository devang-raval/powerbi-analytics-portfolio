"""One row per participant per day for their 8-week window. Days with no row were not worn.

Personal baselines use the previous 28 days only (at least 7 of them).
"""
import numpy as np
import pandas as pd

from config import (BASELINE_DAYS, BASELINE_MIN_DAYS, DISENGAGE_HORIZON, DROPOUT_GAP_DAYS, INTERIM, SHORT_SLEEP_H,
                    WINDOW_DAYS)


def prior_roll(s, fn):
    """Rolling statistic over the previous BASELINE_DAYS calendar rows, excluding today."""
    r = s.shift(1).rolling(BASELINE_DAYS, min_periods=BASELINE_MIN_DAYS)
    return getattr(r, fn)()


def main():
    c = pd.read_pickle(INTERIM / "clean.pkl")
    d, h, pt = c["daily"], c["hourly"], c["participants"].copy()

    # full calendar from each participant's first valid day to the later of their last row or window end
    frames = []
    for _, p in pt.dropna(subset=["first_valid_day"]).iterrows():
        rows = d[d["participant"] == p["participant"]]
        end = max(rows["date"].max(), p["first_valid_day"] + pd.Timedelta(days=WINDOW_DAYS - 1))
        cal = pd.DataFrame({"date": pd.date_range(p["first_valid_day"], end, freq="D")})
        cal["participant"] = p["participant"]
        frames.append(cal)
    cal = pd.concat(frames, ignore_index=True)
    f = cal.merge(d, on=["participant", "date"], how="left")
    f["row_missing"] = f["id"].isna().astype(int)
    f["valid_day"] = f["valid_day"].fillna(0).astype(int)
    f["hours_worn"] = f["hours_worn"].fillna(0)
    f = f.merge(pt[["participant", "round", "first_valid_day"]], on="participant")
    f["study_day"] = (f["date"] - f["first_valid_day"]).dt.days + 1
    f["study_week"] = (f["study_day"] - 1) // 7 + 1
    f["in_window"] = (f["study_day"] <= WINDOW_DAYS).astype(int)
    f["weekday"] = f["date"].dt.day_name().str[:3]
    f["weekend"] = (f["date"].dt.dayofweek >= 5).astype(int)
    f = f.sort_values(["participant", "date"]).reset_index(drop=True)

    g = f.groupby("participant", group_keys=False)
    # engagement history (known at the end of each day)
    f["valid_last7"] = g["valid_day"].apply(lambda s: s.rolling(7, min_periods=1).sum())
    f["valid_last14"] = g["valid_day"].apply(lambda s: s.rolling(14, min_periods=1).sum())
    f["hours_worn_last7"] = g["hours_worn"].apply(lambda s: s.rolling(7, min_periods=1).mean())
    f["ema_last7"] = g["ema_answered"].apply(lambda s: s.fillna(0).rolling(7, min_periods=1).sum())

    def since_last(s):
        out, k = [], 10_000
        for v in s:
            k = 0 if v == 1 else k + 1
            out.append(min(k, 10_000))
        return pd.Series(out, index=s.index)
    f["days_since_valid"] = g["valid_day"].apply(since_last)
    # target for the disengagement model: no valid day in the next 7 days
    f["valid_next7"] = g["valid_day"].apply(lambda s: s[::-1].rolling(DISENGAGE_HORIZON, min_periods=DISENGAGE_HORIZON)
                                            .sum()[::-1].shift(-1))
    f["dark_next7"] = np.where(f["valid_next7"].isna(), np.nan, (f["valid_next7"] == 0).astype(float))

    # sleep and personal baselines (valid, non-suspect values only)
    f["sleep_ok"] = f["sleep_hours"].where(f["sleep_suspect"] == 0)
    f["short_sleep"] = np.where(f["sleep_ok"].isna(), np.nan, (f["sleep_ok"] < SHORT_SLEEP_H).astype(float))
    for col, name in [("resting_hr_valid", "rhr"), ("sleep_ok", "sleep"), ("steps_valid", "steps")]:
        f[f"{name}_baseline"] = g[col].apply(lambda s: prior_roll(s, "median"))
        f[f"{name}_baseline_sd"] = g[col].apply(lambda s: prior_roll(s, "std"))
    f["rhr_dev"] = f["resting_hr_valid"] - f["rhr_baseline"]
    f["rhr_z"] = f["rhr_dev"] / f["rhr_baseline_sd"].clip(lower=1.0)   # floor the SD at 1 bpm
    f["sleep_dev"] = f["sleep_ok"] - f["sleep_baseline"]
    f["steps_vs_baseline"] = f["steps_valid"] / f["steps_baseline"] - 1
    f["prev_resting_hr"] = g["resting_hr_valid"].shift(1)
    f["prev_valid"] = g["valid_day"].shift(1)

    # participant table
    w = f[f["in_window"] == 1]
    agg = w.groupby("participant").agg(valid_days=("valid_day", "sum"),
                                       last_valid_day=("study_day", lambda s: s[w.loc[s.index, "valid_day"] == 1].max()),
                                       median_hours_worn=("hours_worn", lambda s: s[s > 0].median()),
                                       ema_days=("ema_answered", lambda s: s.fillna(0).sum()),
                                       median_steps=("steps_valid", "median"),
                                       median_rhr=("resting_hr_valid", "median"),
                                       median_sleep=("sleep_ok", "median"))
    agg["adherence"] = agg["valid_days"] / WINDOW_DAYS
    agg["dropped_out"] = (agg["last_valid_day"] <= WINDOW_DAYS - DROPOUT_GAP_DAYS).astype(int)
    agg["km_time"] = np.where(agg["dropped_out"] == 1, agg["last_valid_day"], WINDOW_DAYS)
    week = w.pivot_table(index="participant", columns="study_week", values="valid_day", aggfunc="sum")
    agg["week1_valid_days"] = week[1]
    agg["week8_valid_days"] = week[8]
    pt = pt.merge(agg.reset_index(), on="participant", how="left")
    late = (pt["first_valid_day"] - pt["first_row"]).dt.days
    pt["late_start_days"] = late

    # hourly profile
    h = h[h["participant"].isin(f["participant"].unique())].copy()
    h["weekend"] = (h["date"].dt.dayofweek >= 5).astype(int)
    vd = f.loc[f["valid_day"] == 1, ["participant", "date"]].assign(valid=1)
    h = h.merge(vd, on=["participant", "date"], how="left")
    h["valid_day"] = h["valid"].fillna(0).astype(int)

    print(f.shape, f["in_window"].sum(), f.loc[f["in_window"] == 1, "valid_day"].mean().round(3))
    print(pt[["adherence", "dropped_out"]].describe().round(3))
    print(pt.groupby("round")[["adherence", "dropped_out"]].mean().round(3))
    pd.to_pickle({"days": f, "participants": pt, "hourly": h, "surveys": c["surveys"]}, INTERIM / "features.pkl")


if __name__ == "__main__":
    main()
