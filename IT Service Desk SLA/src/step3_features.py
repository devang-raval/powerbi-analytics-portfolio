"""Calendar, backlog at opening and caller history. Only uses what is known when a ticket is opened."""
import json

import numpy as np
import pandas as pd

from config import BRIDGES, HOLIDAYS, INTERIM, STABLE_SLA, WINDOW_END, WINDOW_START


def day_type(dates):
    s = pd.Series(dates).dt.strftime("%Y-%m-%d")
    out = np.where(s.isin(HOLIDAYS), "Holiday", np.where(s.isin(BRIDGES), "Bridge day",
                   np.where(pd.Series(dates).dt.dayofweek >= 5, "Weekend", "Working day")))
    return out


def open_count(opened, ended, at):
    """Tickets open at each time in `at`: opened strictly before, not yet ended."""
    o = np.sort(opened.values)
    e = np.sort(ended.values)
    return np.searchsorted(o, at.values, side="left") - np.searchsorted(e, at.values, side="right")


def main():
    inc = pd.read_csv(INTERIM / "incidents.csv", parse_dates=["opened_at", "resolved_at", "closed_at"])
    inc = inc.sort_values("opened_at").reset_index(drop=True)
    inc["ended_at"] = inc["resolved_at"].fillna(inc["closed_at"])

    # calendar
    o = inc["opened_at"]
    inc["opened_date"] = o.dt.normalize()
    inc["opened_hour"] = o.dt.hour
    inc["opened_dow"] = o.dt.day_name().str[:3]
    inc["day_type"] = day_type(inc["opened_date"])
    inc["business_hours"] = ((o.dt.hour >= 8) & (o.dt.hour < 18) & (inc["day_type"] == "Working day")).astype(int)
    inc["opened_week"] = (inc["opened_date"] - pd.to_timedelta(o.dt.dayofweek, unit="D"))

    # open tickets when this one arrived, for the desk and the first group
    # clipped at 0 for tickets opened and resolved in the same minute
    inc["backlog_at_open"] = open_count(inc["opened_at"], inc["ended_at"], inc["opened_at"]).clip(min=0)
    inc["group_backlog_at_open"] = 0
    for _, g in inc.groupby("first_group"):
        inc.loc[g.index, "group_backlog_at_open"] = open_count(g["opened_at"], g["ended_at"], g["opened_at"]).clip(min=0)

    # earlier tickets from the same caller
    inc["caller_prior_tickets"] = inc.groupby("caller_id").cumcount()
    inc["caller_tickets_7d"] = 0
    for _, g in inc.groupby("caller_id"):
        t = g["opened_at"].values
        inc.loc[g.index, "caller_tickets_7d"] = np.arange(len(t)) - np.searchsorted(t, t - np.timedelta64(7, "D"))
    inc.loc[inc["caller_id"].isna(), ["caller_prior_tickets", "caller_tickets_7d"]] = 0

    inc["first_assignee_missing"] = inc["first_assignee"].isna().astype(int)
    inc["first_group"] = inc["first_group"].fillna("Unassigned")
    inc["final_group"] = inc["final_group"].fillna("Unassigned")
    inc["breached"] = (~inc["made_sla"]).astype(int)
    inc["changed_group"] = (inc["groups_touched"] > 1).astype(int)

    # steady state = first full week that reaches the SLA target
    w = inc[inc["in_window"] == 1]
    weekly = w.groupby("opened_week").agg(tickets=("number", "size"), sla=("made_sla", "mean"))
    full = weekly[weekly.index >= WINDOW_START]
    steady_start = full[full["sla"] >= STABLE_SLA].index.min()
    inc["period"] = np.where(inc["in_window"] == 0, "Outside window",
                             np.where(inc["opened_at"] < steady_start, "Stabilisation", "Steady state"))

    # daily series
    days = pd.date_range(WINDOW_START, WINDOW_END - pd.Timedelta(days=1), freq="D")
    daily = pd.DataFrame({"date": days})
    daily["opened"] = w.groupby("opened_date").size().reindex(days, fill_value=0).values
    for p, g in w.groupby("priority"):
        daily[f"opened_{p[0]}"] = g.groupby("opened_date").size().reindex(days, fill_value=0).values
    res = inc.dropna(subset=["resolved_at"])
    daily["resolved"] = res.groupby(res["resolved_at"].dt.normalize()).size().reindex(days, fill_value=0).values
    eod = pd.Series(days + pd.Timedelta(days=1))
    daily["backlog_end_of_day"] = open_count(inc["opened_at"], inc["ended_at"], eod)
    daily["sla_met_rate"] = w.groupby("opened_date")["made_sla"].mean().reindex(days).round(4).values
    daily["day_type"] = day_type(days)
    daily["dow"] = days.day_name().str[:3]
    daily["period"] = np.where(days < steady_start, "Stabilisation", "Steady state")

    inc.drop(columns=["ended_at"]).to_csv(INTERIM / "incident_features.csv", index=False)
    daily.to_csv(INTERIM / "daily.csv", index=False)
    weekly.reset_index().to_csv(INTERIM / "weekly.csv", index=False)
    (INTERIM / "meta.json").write_text(json.dumps({"steady_start": str(steady_start.date())}), encoding="utf-8")
    print(f"steady state from {steady_start.date()}; incidents {len(inc):,}")
    print(weekly.round(3).to_string())


if __name__ == "__main__":
    main()
