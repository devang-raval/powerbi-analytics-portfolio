"""Features per store and day, for the history and the 6-week forecast calendar together.

Promo days and closures are planned ahead, so using them for future dates is fine.
"""
import numpy as np
import pandas as pd

from config import INTERIM


def run_position(flag, group):
    """1, 2, 3... within each consecutive run of flag == 1, per group; 0 outside runs."""
    starts = (flag != flag.groupby(group).shift()).cumsum()
    pos = flag.groupby([group, starts]).cumcount() + 1
    return np.where(flag == 1, pos, 0)


def days_to_event(dates, event, group, direction):
    """Days since the last event, or until the next one, per group."""
    ev_date = dates.where(event)
    filled = ev_date.groupby(group).ffill() if direction == "since" else ev_date.groupby(group).bfill()
    delta = (dates - filled).dt.days if direction == "since" else (filled - dates).dt.days
    return delta.fillna(99).clip(upper=99).astype(int)


def main():
    t = pd.read_csv(INTERIM / "clean_train.csv", parse_dates=["Date"], dtype={"StateHoliday": str})
    te = pd.read_csv(INTERIM / "clean_test.csv", parse_dates=["Date"], dtype={"StateHoliday": str})
    s = pd.read_csv(INTERIM / "clean_store.csv", parse_dates=["comp_open_date", "promo2_start"])

    t["is_forecast"] = False
    te["is_forecast"] = True
    te["Sales"], te["Customers"] = np.nan, np.nan
    te["is_suspect_zero"], te["is_gap_store"] = False, False
    panel = pd.concat([t, te.drop(columns="Id")], ignore_index=True).sort_values(["Store", "Date"])
    panel = panel.merge(s[["Store", "StoreType", "Assortment", "CompetitionDistance", "comp_open_date",
                           "has_competitor_data", "Promo2", "promo2_start", "promo2_months"]], on="Store", how="left")
    panel["StateHoliday"] = panel["StateHoliday"].astype(str)
    d = panel["Date"]

    panel["year"], panel["month"], panel["day"] = d.dt.year, d.dt.month, d.dt.day
    panel["week_of_year"] = d.dt.isocalendar().week.astype(int)
    panel["day_of_year"] = d.dt.dayofyear
    panel["days_to_christmas"] = (pd.to_datetime(d.dt.year.astype(str) + "-12-25") - d).dt.days.clip(-10, 60)

    # Promo2: a rolling coupon campaign that restarts in specific months once a store has joined
    in_month = [str(m) in str(months).split(",") for m, months in zip(panel["month"], panel["promo2_months"])]
    panel["promo2_active"] = ((panel["Promo2"] == 1) & (d >= panel["promo2_start"]) & np.array(in_month)).astype(int)
    panel["promo_run_day"] = run_position(panel["Promo"], panel["Store"])

    # competitor open yet, and for how long
    months_open = ((d - panel["comp_open_date"]).dt.days / 30.44)
    panel["competitor_open"] = (months_open >= 0).astype(int)
    panel["competitor_months_open"] = months_open.clip(-12, 60).fillna(60)
    panel["log_competitor_distance"] = np.log1p(panel["CompetitionDistance"].fillna(100000))

    # Holidays and closures. Rossmann shops close on Sundays, so only non-Sunday closures count as events.
    g = panel["Store"]
    hol = panel["StateHoliday"] != "0"
    unusual_close = (panel["Open"] == 0) & (panel["DayOfWeek"] != 7) & ~hol
    panel["days_since_holiday"] = days_to_event(d, hol, g, "since")
    panel["days_until_holiday"] = days_to_event(d, hol, g, "until")
    panel["days_since_closure"] = days_to_event(d, unusual_close, g, "since")
    panel["days_until_closure"] = days_to_event(d, unusual_close, g, "until")

    panel["is_open_day_valid"] = (panel["Open"] == 1) & ~panel["is_suspect_zero"]
    panel.to_pickle(INTERIM / "feat_panel.pkl")
    print(f"panel {len(panel):,} rows ({panel.is_forecast.sum():,} forecast rows), "
          f"promo2 active on {panel.promo2_active.mean():.1%} of days")


if __name__ == "__main__":
    main()
