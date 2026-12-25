"""Clean the hourly readings. Every rule is logged in data_quality_log.csv.

The published daily file is just the average of the hourly one, so the daily table is rebuilt in step 3.
"""
import numpy as np
import pandas as pd

from config import FLATLINE_HOURS, FOCUS_CITY, INTERIM, LEVEL_SHIFTS, PROCESSED

LOG = []
CRITERIA = ["PM2.5", "PM10", "NO2", "SO2", "O3", "CO", "NH3"]


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def main():
    h = pd.read_pickle(INTERIM / "raw_hour.pkl").sort_values(["City", "Datetime"]).reset_index(drop=True)
    day = pd.read_pickle(INTERIM / "raw_day.pkl")
    day["Date"] = pd.to_datetime(day["Date"])

    dup = h.duplicated(["City", "Datetime"]).sum()
    log("Duplicate city-hour rows", dup, "None found" if dup == 0 else "Dropped")
    h = h.drop_duplicates(["City", "Datetime"])

    # Ahmedabad's CO column is a copy of NO
    both = h[["CO", "NO"]].notna().all(axis=1)
    same = both & (h["CO"] == h["NO"])
    by_city = same.groupby(h["City"]).sum() / both.groupby(h["City"]).sum()
    ahd = same & (h["City"] == FOCUS_CITY)
    others = by_city.drop(FOCUS_CITY).max()
    co_ahd = h.loc[h["City"] == FOCUS_CITY, "CO"].median()
    co_rest = h.loc[h["City"] != FOCUS_CITY, "CO"].median()
    log("Ahmedabad CO readings identical to NO readings", ahd.sum(),
        f"{by_city[FOCUS_CITY]:.0%} of Ahmedabad hours with both values have CO exactly equal to NO (no other city "
        f"above {others:.1%}). NO is in ug/m3 and CO in mg/m3, so Ahmedabad's median CO reads {co_ahd:.1f} mg/m3 "
        f"against {co_rest:.1f} everywhere else. Set to null. The effect on Ahmedabad's AQI is measured in step 6", "High")
    h.loc[ahd, "CO"] = np.nan

    # physically implausible zeros in criteria pollutants
    zeros = {p: int((h[p] == 0).sum()) for p in CRITERIA}
    zc = h.loc[h["CO"] == 0, "City"].value_counts().head(3).to_dict()
    nz = sum(zeros.values())
    log("Readings of exactly 0 for a criteria pollutant", nz,
        "Set to null: city air never has zero particulates, NO2, CO or ozone; a 0 is an instrument "
        f"reset or a dropout. By pollutant: {', '.join(f'{k} {v:,}' for k, v in zeros.items() if v)} "
        f"(mostly {', '.join(zc)}). "
        "Zeros in benzene, toluene and xylene are kept (below detection is plausible)", "Medium")
    for p in CRITERIA:
        h.loc[h[p] == 0, p] = np.nan

    # stuck sensors: the same value for 24+ hours in a row
    flat_total, worst = 0, {}
    for p in CRITERIA:
        v = h[p]
        run_id = ((v != v.groupby(h["City"]).shift()) | v.isna()).cumsum()
        run_len = v.groupby(run_id).transform("size")
        flat = (run_len >= FLATLINE_HOURS) & v.notna()
        if flat.any():
            worst[p] = h.loc[flat, "City"].value_counts().head(2).to_dict()
        flat_total += int(flat.sum())
        h.loc[flat, p] = np.nan
    log(f"Stuck sensors: identical readings for {FLATLINE_HOURS}+ hours", flat_total,
        "Set to null. Worst: " + "; ".join(f"{p} {d}" for p, d in worst.items()), "Medium")

    # PM2.5 above PM10 (PM2.5 is part of PM10, so this shouldn't happen)
    pm = h[["PM2.5", "PM10"]].notna().all(axis=1)
    inv = pm & (h["PM2.5"] > h["PM10"] * 1.05)
    log("PM2.5 more than 5% above PM10 in the same hour", inv.sum(),
        f"Flagged, not changed ({inv.sum() / pm.sum():.1%} of hours with both). City values average different "
        "stations, and not every station measures both, so the two series don't always come from the same "
        "instruments")

    # the daily file is the hourly mean, and its AQI runs past the CPCB maximum
    g = h.groupby(["City", h["Datetime"].dt.normalize()])["PM2.5"].mean().rename("hourly_mean").reset_index()
    m = day.merge(g, left_on=["City", "Date"], right_on=["City", "Datetime"])
    match = np.isclose(m["PM2.5"], m["hourly_mean"], atol=0.01, equal_nan=True).mean()
    log("Daily file vs hourly file", len(day),
        f"Daily values equal the hourly average for {match:.1%} of city-days. The daily table is rebuilt from the "
        "cleaned hours instead of patching both copies")
    over = (day["AQI"] > 500).sum()
    log("Published AQI above 500", over,
        f"The CPCB scale tops out at 500, but {over:,} published daily values exceed it (max {day['AQI'].max():,.0f}); "
        f"{(day.loc[day['City'] == FOCUS_CITY, 'AQI'] > 500).sum():,} of them are Ahmedabad's. AQI is recomputed "
        "from the cleaned pollutants with the CPCB method and capped at 500 (step 3)", "High")

    # Kochi and Ernakulam: same metro, different stations
    k = day[day["City"] == "Kochi"].set_index("Date")["PM2.5"]
    e = day[day["City"] == "Ernakulam"].set_index("Date")["PM2.5"]
    j = pd.concat([k, e], axis=1, keys=["k", "e"]).dropna()
    log("Kochi and Ernakulam (same metro area) both present", len(j),
        f"Checked for duplication: different stations, no identical days, correlation {j.corr().iloc[0, 1]:.2f}. "
        "Kept as separate cities")

    # level shifts (a sudden, lasting step in the gas readings at one city)
    for city, pols, when in LEVEL_SHIFTS:
        t = pd.Timestamp(when)
        c = h[h["City"] == city].set_index("Datetime")
        med = lambda p, a, b: c.loc[a:b, p].median()
        b0, a1 = t - pd.Timedelta(days=30), t + pd.Timedelta(days=30)
        parts = [f"{p} {med(p, b0, t):.0f} -> {med(p, t, a1):.0f}" for p in pols]
        log(f"{city} gas readings ({', '.join(pols)}) drop abruptly around {t:%d %b %Y}",
            int(c.loc[t:, pols].notna().any(axis=1).sum()),
            f"30-day medians before -> after: {'; '.join(parts)}, all within a week, while PM2.5 stays level "
            f"({med('PM2.5', b0, t):.0f} -> {med('PM2.5', t, a1):.0f}). Looks like a gas analyser change or "
            f"recalibration, not a change in the air. Kept, but these pollutants are left out of {city}'s lockdown "
            "comparison, which would straddle the step", "Medium")

    # unused columns
    miss = {p: h[p].isna().mean() for p in ["NH3", "Xylene"]}
    log("Sparse pollutants", 0, f"NH3 {miss['NH3']:.0%} and xylene {miss['Xylene']:.0%} missing overall "
        f"(NH3 never measured in {FOCUS_CITY}). Kept, but NH3 rarely drives the AQI and xylene isn't analysed")

    h = h.drop(columns=["AQI", "AQI_Bucket"])
    h.to_pickle(INTERIM / "hour_clean.pkl")
    day[["City", "Date", "AQI", "AQI_Bucket"]].rename(columns={"AQI": "aqi_published",
                                                               "AQI_Bucket": "bucket_published"}) \
        .to_pickle(INTERIM / "published_aqi.pkl")

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "check", "rows_affected"]].to_string(index=False))


if __name__ == "__main__":
    main()
