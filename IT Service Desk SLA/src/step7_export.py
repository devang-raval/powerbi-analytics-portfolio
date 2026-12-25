"""Write the tables that Power BI loads."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED

PRIORITY_SORT = {"1 - Critical": 1, "2 - High": 2, "3 - Moderate": 3, "4 - Low": 4}
TIER_SORT = {"High": 1, "Medium": 2, "Low": 3}


def main():
    inc = pd.read_csv(INTERIM / "labelled_incidents.csv", parse_dates=["opened_at", "resolved_at", "closed_at"])
    inc = inc.sort_values("opened_at").reset_index(drop=True)
    inc.insert(0, "incident_key", np.arange(1, len(inc) + 1))
    keys = inc.set_index("number")["incident_key"]

    cols = ["incident_key", "number", "opened_at", "opened_date", "opened_hour", "opened_dow", "day_type", "period",
            "in_window", "priority", "impact", "urgency", "contact_type", "category", "subcategory", "u_symptom",
            "location", "caller_id", "first_group", "final_group", "made_sla", "breached", "resolved_at",
            "closed_at", "resolution_hours", "closed_code", "reassignment_count", "reopen_count", "updates",
            "groups_touched", "changed_group", "ever_awaiting_user", "problem_linked", "ping_pong",
            "frequent_caller", "caller_tickets_window", "backlog_at_open", "breach_score", "risk_tier",
            "score_source"]
    f = inc[cols].copy()
    f["opened_date"] = pd.to_datetime(f["opened_date"]).dt.date
    f.insert(f.columns.get_loc("resolved_at") + 1, "resolved_date", f["resolved_at"].dt.date)
    for c in ["made_sla", "ever_awaiting_user", "problem_linked"]:
        f[c] = f[c].astype(int)
    f["priority_sort"] = f["priority"].map(PRIORITY_SORT)
    f["risk_tier_sort"] = f["risk_tier"].map(TIER_SORT)
    f["resolution_hours"] = f["resolution_hours"].round(3)
    f["breach_score"] = f["breach_score"].round(4)

    ev = pd.read_csv(INTERIM / "events.csv", usecols=["number", "event_seq", "incident_state", "sys_updated_at",
                                                     "assignment_group", "assigned_to", "made_sla",
                                                     "reassignment_count"])
    ev.insert(0, "incident_key", ev["number"].map(keys))
    ev = ev.drop(columns="number")
    ev["made_sla"] = ev["made_sla"].astype(int)
    ev["assignment_group"] = ev["assignment_group"].fillna("Unassigned")

    groups = sorted(set(f["first_group"]) | set(f["final_group"]) | set(ev["assignment_group"]))
    sc = pd.read_csv(PROCESSED / "group_scorecard.csv").rename(columns={"final_group": "group"})
    dim_group = pd.DataFrame({"group": groups}).merge(
        sc[["group", "tickets", "sla_rate", "ci_low", "ci_high", "median_res_hours", "ping_pong_rate", "scorecard"]],
        on="group", how="left")
    dim_group["scorecard"] = dim_group["scorecard"].fillna("Too few tickets to score")
    dim_group["team"] = np.where(dim_group["group"] == "Group 70", "Service desk (L1)", "Resolver groups")
    dim_group["scorecard_sort"] = dim_group["scorecard"].map(
        {"Service desk (L1)": 1, "Above resolver average": 2, "In line": 3, "Below resolver average": 4,
         "Too few tickets to score": 5})
    dim_team = pd.DataFrame({"team": ["Service desk (L1)", "Resolver groups"],
                             "team_email": ["service.desk@itsm-demo.com", "resolver.lead@itsm-demo.com"]})

    daily = pd.read_csv(INTERIM / "daily.csv")
    out = {"fact_incident": f, "fact_incident_event": ev, "dim_group": dim_group, "dim_team": dim_team,
           "fact_daily": daily}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<22} {len(df):>8,} rows")
    assert f["incident_key"].is_unique and ev["incident_key"].notna().all()
    assert set(f["final_group"]) <= set(dim_group["group"]) and set(f["first_group"]) <= set(dim_group["group"])


if __name__ == "__main__":
    main()
