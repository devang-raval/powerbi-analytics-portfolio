"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED, ROUND2_FROM, SURVEYS, VALID_DAY_HR_MINUTES

LOG = []
MOODS = ["ALERT", "HAPPY", "NEUTRAL", "RESTED/RELAXED", "SAD", "TENSE/ANXIOUS", "TIRED"]
PLACES = ["ENTERTAINMENT", "GYM", "HOME", "HOME_OFFICE", "OTHER", "OUTDOORS", "TRANSIT", "WORK/SCHOOL"]
ZONES = ["minutes_below_default_zone_1", "minutes_in_default_zone_1", "minutes_in_default_zone_2",
         "minutes_in_default_zone_3"]


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def bmi_band(v):
    if pd.isna(v):
        return "Not reported"
    if v == "<19":
        return "Under 19"
    if v == ">=30":
        return "30+"
    if v == ">=25":
        return "25+ (binned)"
    x = float(v)
    return "19-24" if x < 25 else ("25-29" if x < 30 else "30+")


def main():
    raw = pd.read_pickle(INTERIM / "raw.pkl")
    d, h, surveys = raw["daily"].drop(columns="Unnamed: 0").copy(), raw["hourly"].copy(), raw["surveys"]
    n = len(d)
    d["date"] = pd.to_datetime(d["date"])

    # wear time
    d["hr_minutes"] = d[ZONES].sum(axis=1, min_count=1)
    d["hours_worn"] = (d["hr_minutes"] / 60).round(2)
    d["valid_day"] = (d["hr_minutes"] >= VALID_DAY_HR_MINUTES).astype(int)
    fake = (d["hr_minutes"].isna()) & (d["sedentary_minutes"] == 1440)
    log("Days with no heart-rate signal still report calories and 1,440 sedentary minutes", fake.sum(),
        f"{fake.sum():,} rows: the band wasn't worn, but Fitbit fills in a resting-metabolism calorie estimate "
        f"(median {d.loc[fake, 'calories'].median():,.0f} kcal) and a full day of 'sedentary' time. Counting them as "
        "real days would invent a very lazy population. Wear time is taken from heart-rate minutes instead", "High")
    low = d["hr_minutes"].between(1, VALID_DAY_HR_MINUTES - 1)
    log(f"Partly worn days (under {VALID_DAY_HR_MINUTES // 60} h of heart-rate signal)", low.sum(),
        f"Median steps on these days {d.loc[low, 'steps'].median():,.0f} vs {d.loc[d['valid_day'] == 1, 'steps'].median():,.0f} on "
        f"valid days. Kept, but activity and resting-HR figures use valid days (10+ h) only, the usual "
        "accelerometry rule", "High")
    for c in ["steps", "calories", "distance", "sedentary_minutes", "lightly_active_minutes",
              "moderately_active_minutes", "very_active_minutes", "resting_hr", "bpm"]:
        d[c + "_valid"] = d[c].where(d["valid_day"] == 1)

    # sleep
    d["sleep_hours"] = d["minutesAsleep"] / 60
    d["time_in_bed_hours"] = d["sleep_duration"] / 3.6e6
    log("Sleep duration in milliseconds", d["sleep_duration"].notna().sum(),
        "Converted to hours. Fitbit files a night under the date you wake up, so a row's sleep is the night before "
        "that day's steps and heart rate")
    part = d["sleep_hours"] < 3
    long_ = d["time_in_bed_hours"] > 14
    d["sleep_suspect"] = (part | long_).astype(int)
    log("Implausible sleep records", int(part.sum() + long_.sum()),
        f"{part.sum()} nights under 3 h asleep (usually a partly tracked night or a nap logged as main sleep) and "
        f"{long_.sum()} over 14 h in bed. Flagged and left out of sleep averages and sleep-effect analysis", "Medium")

    # other measures
    z = (d["stress_score"] == 0).sum()
    d.loc[d["stress_score"] == 0, "stress_score"] = np.nan
    log("Stress score of 0", z, "Fitbit's Stress Management Score runs 1-100 (higher = fewer signs of stress); "
        "0 means it wasn't computed. Set to blank", "Medium")
    for c in ["sleep_points_percentage", "exertion_points_percentage", "responsiveness_points_percentage"]:
        d.loc[d[c] == 0, c] = np.nan

    # demographics: binned for anonymity, filled per participant
    demo = d.groupby("id")[["age", "gender", "bmi"]].agg(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan)
    blank_demo = d[["age", "gender", "bmi"]].isna().any(axis=1).sum()
    d = d.drop(columns=["age", "gender", "bmi"]).merge(demo, left_on="id", right_index=True)
    log("Demographics blank on some days", blank_demo,
        "Age, gender and BMI don't change within a participant, so they're filled from the participant's own "
        f"rows. Still unknown after that: age {demo['age'].isna().sum()}, gender {demo['gender'].isna().sum()}, "
        f"BMI {demo['bmi'].isna().sum()} participants")
    demo["bmi_band"] = demo["bmi"].map(bmi_band)
    log("BMI mixes numbers with bins ('<19', '>=25', '>=30')", (demo["bmi"].isin(["<19", ">=25", ">=30"])).sum(),
        "The publishers binned rare values for anonymity, and age is only '<30' / '>=30'. BMI becomes a band; "
        "'>=25' can't be split further, so it keeps its own '25+ (binned)' label rather than being guessed into "
        "25-29 or 30+")

    # EMA (SEMA) mood and place
    d["ema_answered"] = d[MOODS].notna().any(axis=1).astype(int)
    log("Mood and place check-ins (SEMA) on a minority of days", d["ema_answered"].sum(),
        f"Answered on {d['ema_answered'].mean():.0%} of participant-days. Blank means 'not asked or not answered', "
        "never 'not tired'. Mood shares use answered days only", "Medium")

    # participants: enrolment = first valid day
    first_row = d.groupby("id")["date"].min()
    first_valid = d[d["valid_day"] == 1].groupby("id")["date"].min()
    never = sorted(set(d["id"]) - set(first_valid.index))
    log("Participant with no valid day at all", len(never),
        "Kept in the participant table (counted as enrolled, never engaged) but has no study days")
    late = ((first_valid - first_row.reindex(first_valid.index)).dt.days >= 14)
    log("Late starters: rows long before the first valid day", late.sum(),
        f"{late.sum()} participants have rows from their sign-up date but only started wearing the band 14+ days "
        "(up to several months) later. Each participant's study clock starts at their first valid day, so "
        "'week 1' means the same thing for everyone", "Medium")
    part_tab = pd.DataFrame({"id": sorted(d["id"].unique())})
    part_tab["first_row"] = part_tab["id"].map(first_row)
    part_tab["first_valid_day"] = part_tab["id"].map(first_valid)
    part_tab["round"] = np.where(part_tab["first_valid_day"].isna(), "Never wore it",
                                 np.where(part_tab["first_valid_day"] >= ROUND2_FROM, "Round 2 (Oct-Nov 2021)",
                                          "Round 1 (May-Jun 2021)"))
    part_tab = part_tab.sort_values(["first_valid_day", "id"], na_position="last").reset_index(drop=True)
    part_tab["participant"] = [f"P{i:02d}" for i in range(1, len(part_tab) + 1)]
    part_tab = part_tab.merge(demo.reset_index(), on="id")
    code = part_tab.set_index("id")["participant"]
    d["participant"] = d["id"].map(code)
    log("Participant IDs are 24-character hashes", d["id"].nunique(),
        "Replaced with P01-P71 (ordered by first valid day) in every exported table. The hash stays only in the "
        "interim files; the dashboard never needs it")

    # hourly
    h["date"] = pd.to_datetime(h["date"])
    dup = h.duplicated(["id", "date", "hour"]).sum()
    who = h[h.duplicated(["id", "date", "hour"], keep=False)]
    same = who.groupby(["id", "date", "hour"])[["bpm", "steps", "calories"]].nunique().le(1).all(axis=1).mean()
    h = (h.sort_values(["id", "date", "hour"]).drop_duplicates(["id", "date", "hour"], keep="first")
         [["id", "date", "hour", "bpm", "steps", "calories"]].reset_index(drop=True))
    log("Duplicate participant-date-hour rows in the hourly file", dup,
        f"{who['id'].nunique()} participants, mostly the midnight hour. The repeated rows carry identical values "
        f"({same:.0%} of pairs), so it's a double export, not two readings. Kept the first copy; summing would "
        "double-count those hours' steps")
    h["worn"] = h["bpm"].notna().astype(int)
    h["participant"] = h["id"].map(code)

    # surveys
    sv = {}
    for k in SURVEYS:
        s = surveys[k].drop(columns=[c for c in surveys[k].columns if c.startswith("Unnamed")]).copy()
        s["submitdate"] = pd.to_datetime(s["submitdate"])
        s["participant"] = s["user_id"].map(code)
        sv[k] = s
    covered = len(set().union(*[set(sv[k]["user_id"]) for k in SURVEYS]))
    log("Surveys answered by a subset", sum(len(v) for v in sv.values()),
        f"{covered} of {len(code)} participants answered at least one survey; personality was taken once by "
        f"{sv['personality']['user_id'].nunique()}. Survey links are reported with their sample sizes")

    pd.to_pickle({"daily": d, "hourly": h, "surveys": sv, "participants": part_tab}, INTERIM / "clean.pkl")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    pd.set_option("display.max_colwidth", 200)
    print(dq[["rule_id", "check", "rows_affected"]].to_string(index=False))
    print(part_tab["round"].value_counts())
    assert len(d) == n


if __name__ == "__main__":
    main()
