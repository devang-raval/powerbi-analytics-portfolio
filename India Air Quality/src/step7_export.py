"""Write the tables that Power BI loads."""
import numpy as np
import pandas as pd

from config import BREAKPOINTS, BUCKETS, INDEX_BANDS, INTERIM, POLLUTANTS, PROCESSED, REGIONS, SEASONS

BUCKET_COLORS = {"Good": "#1baf7a", "Satisfactory": "#9fd36b", "Moderate": "#f2d04b", "Poor": "#eb6834",
                 "Very Poor": "#c0392b", "Severe": "#6d1b1b"}


def main():
    d = pd.read_pickle(INTERIM / "labelled_daily.pkl")
    keep = (["City", "Date"] + POLLUTANTS + ["CO_8h_max", "O3_8h_max", "hours_recorded"]
            + [c for c in d.columns if c.startswith("si_")]
            + ["aqi", "aqi_bucket", "dominant_pollutant", "sub_indices_available", "aqi_published", "bucket_published",
               "aqi_if_co_kept", "year", "month", "season", "dow", "is_weekend", "diwali_offset", "lockdown_phase",
               "month_completeness", "month_status", "episode_id", "in_episode"])
    f = d[keep].copy()
    f["Date"] = f["Date"].dt.date
    for c in POLLUTANTS + ["CO_8h_max", "O3_8h_max"]:
        f[c] = f[c].round(2)
    f["bucket_sort"] = f["aqi_bucket"].map({b[1]: i for i, b in enumerate(BUCKETS, 1)})
    f["season_sort"] = f["season"].map({"Winter": 1, "Summer": 2, "Monsoon": 3, "Post-monsoon": 4})
    f["episode_id"] = f["episode_id"].astype("Int64")

    st = pd.read_pickle(INTERIM / "raw_stations.pkl")
    fc_cities = set(pd.read_csv(INTERIM / "forecast_cities.csv")["City"])
    sc = pd.read_csv(PROCESSED / "city_year_scorecard.csv")
    tier19 = sc[sc["year"] == 2019].set_index("City")["tier"]
    cities = sorted(d["City"].unique())
    dim_city = pd.DataFrame({"City": cities})
    dim_city["State"] = dim_city["City"].map(st.groupby("City")["State"].first())
    dim_city["stations"] = dim_city["City"].map(st.groupby("City").size()).astype(int)
    dim_city["region"] = dim_city["City"].map({c: r for r, cs in REGIONS.items() for c in cs})
    dim_city["forecast_city"] = dim_city["City"].isin(fc_cities).astype(int)
    dim_city["tier_2019"] = dim_city["City"].map(tier19).fillna("No 2019 data")
    first = d.dropna(subset=["aqi"]).groupby("City")["Date"].agg(["min", "max"])
    dim_city["first_valid_day"] = dim_city["City"].map(first["min"]).dt.date
    dim_city["last_valid_day"] = dim_city["City"].map(first["max"]).dt.date
    dim_team = pd.DataFrame({"region": list(REGIONS),
                             "team_email": [f"{r.lower().replace(' & ', '-').replace(' ', '-')}@aq-demo.in"
                                            for r in REGIONS]})

    h = pd.read_pickle(INTERIM / "hour_clean.pkl")
    h["season"] = h["Datetime"].dt.month.map(SEASONS)
    h["hour"] = h["Datetime"].dt.hour
    prof = h.groupby(["City", "season", "hour"])[["PM2.5", "NO2", "O3", "CO"]].mean().round(2).reset_index()

    buckets = pd.DataFrame({"aqi_bucket": [b[1] for b in BUCKETS],
                            "aqi_low": [0] + [b[0] + 1 for b in BUCKETS[:-1]],
                            "aqi_high": [b[0] for b in BUCKETS],
                            "color": [BUCKET_COLORS[b[1]] for b in BUCKETS],
                            "bucket_sort": range(1, len(BUCKETS) + 1)})
    bp = pd.DataFrame([{"pollutant": p, "band": i + 1, "conc_low": v[i], "conc_high": v[i + 1],
                        "index_low": INDEX_BANDS[i][0], "index_high": INDEX_BANDS[i][1],
                        "unit": "mg/m3" if p == "CO" else "ug/m3",
                        "averaging": "8-hour max" if p in ("CO", "O3") else "24-hour mean"}
                       for p, v in BREAKPOINTS.items() for i in range(len(INDEX_BANDS))])

    out = {"fact_air_daily": f, "fact_hour_profile": prof, "dim_city": dim_city, "dim_region_team": dim_team,
           "dim_aqi_bucket": buckets, "aqi_breakpoints": bp}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<22} {len(df):>8,} rows")
    assert not f.duplicated(["City", "Date"]).any()
    assert set(f["City"]) == set(dim_city["City"]) and dim_city["region"].notna().all()
    assert np.isin(f["aqi_bucket"].dropna().unique(), buckets["aqi_bucket"]).all()


if __name__ == "__main__":
    main()
