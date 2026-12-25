"""Pollution episodes (3+ days in a row above AQI 200), month completeness and a yearly scorecard per city."""
import numpy as np
import pandas as pd

from config import BUCKETS, COMPLETE_MONTH, EPISODE_AQI, EPISODE_DAYS, INTERIM, PROCESSED


def main():
    d = pd.read_pickle(INTERIM / "daily.pkl").sort_values(["City", "Date"]).reset_index(drop=True)

    # episodes: runs of consecutive calendar days with AQI > 200 (a missing day breaks the run)
    bad = d["aqi"] > EPISODE_AQI
    gap = d.groupby("City")["Date"].diff().dt.days.ne(1)
    run = (bad.ne(bad.groupby(d["City"]).shift()) | gap).cumsum()
    run_len = bad.groupby(run).transform("sum")
    is_ep = bad & (run_len >= EPISODE_DAYS)
    ep_ids = {r: i for i, r in enumerate(run[is_ep].unique(), 1)}
    d["episode_id"] = np.where(is_ep, run.map(ep_ids), np.nan)
    d["in_episode"] = is_ep.astype(int)

    eps = (d[is_ep].groupby("episode_id")
           .agg(City=("City", "first"), start=("Date", "min"), end=("Date", "max"), days=("Date", "size"),
                peak_aqi=("aqi", "max"), mean_aqi=("aqi", "mean"), mean_pm25=("PM2.5", "mean"),
                season=("season", lambda s: s.mode().iloc[0]),
                main_pollutant=("dominant_pollutant", lambda s: s.mode().iloc[0]))
           .reset_index())
    eps["episode_id"] = eps["episode_id"].astype(int)
    eps["mean_aqi"] = eps["mean_aqi"].round(1)
    eps["mean_pm25"] = eps["mean_pm25"].round(1)
    print(f"episodes {len(eps)}; longest {eps['days'].max()} days; by city:",
          eps.groupby("City")["days"].sum().sort_values(ascending=False).head(6).to_dict())

    # city-year scorecard
    cy = d.groupby(["City", "year"]).agg(days=("Date", "size"), valid_days=("aqi", "count"),
                                         median_aqi=("aqi", "median"), mean_pm25=("PM2.5", "mean"),
                                         poor_or_worse_days=("aqi", lambda s: int((s > 200).sum())),
                                         episode_days=("in_episode", "sum"),
                                         main_pollutant=("dominant_pollutant",
                                                         lambda s: s.mode().iloc[0] if s.notna().any() else None))
    cy["coverage"] = cy["valid_days"] / cy["days"]
    cy["share_poor_or_worse"] = cy["poor_or_worse_days"] / cy["valid_days"].replace(0, np.nan)
    edges = [-1] + [b[0] for b in BUCKETS]
    cy["tier"] = pd.cut(cy["median_aqi"], bins=edges, labels=[b[1] for b in BUCKETS]).astype(object)
    cy.loc[cy["coverage"] < COMPLETE_MONTH, "tier"] = "Not enough data"
    cy = cy.reset_index().round(4)
    print(cy[cy["year"] == 2019].sort_values("median_aqi")[["City", "median_aqi", "tier", "coverage"]].to_string())

    eps.to_csv(PROCESSED / "pollution_episodes.csv", index=False)
    cy.to_csv(PROCESSED / "city_year_scorecard.csv", index=False)
    d.to_pickle(INTERIM / "labelled_daily.pkl")


if __name__ == "__main__":
    main()
