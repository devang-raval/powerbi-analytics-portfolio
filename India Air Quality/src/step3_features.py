"""Rebuild the daily table and recompute the AQI with the CPCB method.

24-hour means for PM10, PM2.5, NO2, SO2 and NH3, highest 8-hour mean for CO and O3. AQI is the highest
sub-index and needs three pollutants, one of them PM2.5 or PM10. Capped at 500.
"""
import numpy as np
import pandas as pd

from config import (AVG_24H, BREAKPOINTS, BUCKETS, COMPLETE_MONTH, DIWALI, FOCUS_CITY, INDEX_BANDS, INTERIM,
                    LOCKDOWN, MAX_8H, MIN_8H_HOURS, MIN_HOURS, POLLUTANTS, REGIONS, SEASONS)


def sub_index(conc, pollutant, cap=True):
    bp = BREAKPOINTS[pollutant]
    c = np.asarray(conc, dtype=float)
    out = np.full(c.shape, np.nan)
    for i, (ilo, ihi) in enumerate(INDEX_BANDS):
        lo, hi = bp[i], bp[i + 1]
        top = i == len(INDEX_BANDS) - 1
        m = (c >= lo) & ((c <= hi) | top)
        out[m] = ilo + (c[m] - lo) * (ihi - ilo) / (hi - lo)
    return np.minimum(out, 500) if cap else out


def bucket(aqi):
    edges = [-1] + [b[0] for b in BUCKETS]
    return pd.cut(aqi, bins=edges, labels=[b[1] for b in BUCKETS]).astype(object)


def daily_from_hours(h):
    h = h.copy()
    h["Date"] = h["Datetime"].dt.normalize()
    g = h.groupby(["City", "Date"])
    means = g[POLLUTANTS].mean()
    counts = g[POLLUTANTS].count()
    d = means.where(counts >= MIN_HOURS)
    d["hours_recorded"] = g.size()
    # highest 8-hour rolling mean in the day (on a gap-filled hourly grid)
    for p in MAX_8H:
        parts = []
        for city, c in h.groupby("City"):
            s = c.set_index("Datetime")[p].asfreq("h")
            r = s.rolling(8, min_periods=MIN_8H_HOURS).mean()
            parts.append(pd.DataFrame({"City": city, "Date": r.index.normalize(), "v": r.values}))
        r = pd.concat(parts).groupby(["City", "Date"])["v"].max()
        d[f"{p}_8h_max"] = r.reindex(d.index)
        d.loc[counts[p] < MIN_HOURS, f"{p}_8h_max"] = np.nan
    return d.reset_index()


def add_aqi(d, cap=True, suffix=""):
    si = pd.DataFrame(index=d.index)
    for p in AVG_24H:
        si[p] = sub_index(d[p], p, cap)
    for p in MAX_8H:
        si[p] = sub_index(d[f"{p}_8h_max"], p, cap)
    n = si.notna().sum(axis=1)
    valid = (n >= 3) & si[["PM2.5", "PM10"]].notna().any(axis=1)
    aqi = si.max(axis=1).where(valid)
    if suffix:
        d[f"aqi{suffix}"] = aqi.round(0)
        return d
    for p in si.columns:
        d[f"si_{p}"] = si[p].round(1)
    d["aqi"] = aqi.round(0)
    d["dominant_pollutant"] = si.fillna(-1).idxmax(axis=1).where(valid)
    d["sub_indices_available"] = n
    d["aqi_bucket"] = bucket(d["aqi"])
    return d


def main():
    h = pd.read_pickle(INTERIM / "hour_clean.pkl")
    d = add_aqi(daily_from_hours(h))
    d = add_aqi(d, cap=False, suffix="_uncapped")

    # what Ahmedabad's AQI would be with the copied CO left in
    raw = pd.read_pickle(INTERIM / "raw_hour.pkl")
    ra = daily_from_hours(raw[raw["City"] == FOCUS_CITY].drop(columns=["AQI", "AQI_Bucket"]))
    ra = add_aqi(ra)
    d = d.merge(ra[["City", "Date", "aqi"]].rename(columns={"aqi": "aqi_if_co_kept"}), on=["City", "Date"], how="left")

    pub = pd.read_pickle(INTERIM / "published_aqi.pkl")
    d = d.merge(pub, on=["City", "Date"], how="left")

    # calendar
    d["year"] = d["Date"].dt.year
    d["month"] = d["Date"].dt.month
    d["season"] = d["month"].map(SEASONS)
    d["dow"] = d["Date"].dt.day_name().str[:3]
    d["is_weekend"] = (d["Date"].dt.dayofweek >= 5).astype(int)
    dw = pd.to_datetime(DIWALI)
    off = np.array([(d["Date"] - x).dt.days.values for x in dw])
    nearest = off[np.abs(off).argmin(axis=0), np.arange(len(d))]
    d["diwali_offset"] = np.where(np.abs(nearest) <= 14, nearest, np.nan)
    d["lockdown_phase"] = "Before lockdown"
    for start, end, name in LOCKDOWN:
        d.loc[(d["Date"] >= start) & (d["Date"] <= end), "lockdown_phase"] = name
    d.loc[d["Date"] < "2020-01-01", "lockdown_phase"] = "Before 2020"
    d["region"] = d["City"].map({c: r for r, cs in REGIONS.items() for c in cs})

    # completeness by city-month
    d["ym"] = d["Date"].dt.to_period("M")
    days_in = d["Date"].dt.days_in_month
    comp = d.groupby(["City", "ym"])["aqi"].count() / d.groupby(["City", "ym"])["Date"].first().dt.days_in_month
    d["month_completeness"] = d.set_index(["City", "ym"]).index.map(comp).values.round(3)
    d["month_status"] = np.where(d["month_completeness"] >= COMPLETE_MONTH, "Complete",
                                 np.where(d["month_completeness"] > 0, "Partial", "No AQI"))
    d = d.drop(columns=["ym"])
    del days_in

    assert d["region"].notna().all()
    d.to_pickle(INTERIM / "daily.pkl")
    v = d.dropna(subset=["aqi"])
    print(f"city-days {len(d):,}, with valid AQI {len(v):,}")
    print(v["dominant_pollutant"].value_counts(normalize=True).round(3).to_dict())
    o = d[(d["City"] != FOCUS_CITY)].dropna(subset=["aqi_uncapped", "aqi_published"])
    print("vs published (other cities): median abs diff", (o["aqi_uncapped"] - o["aqi_published"]).abs().median(),
          "bucket agreement", (bucket(o["aqi_uncapped"].clip(upper=500)) == o["bucket_published"]).mean().round(3))


if __name__ == "__main__":
    main()
