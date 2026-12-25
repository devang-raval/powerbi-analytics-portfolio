"""Clean the event log and build one row per incident.

Attributes come from the first event (what was known when the ticket was opened) and outcomes from the last.
Mixing them would leak the answer into the breach model.
"""
import numpy as np
import pandas as pd

from config import DATE_FMT, INTERIM, PROCESSED, WINDOW_END, WINDOW_START

LOG = []
DATES = ["opened_at", "sys_created_at", "sys_updated_at", "resolved_at", "closed_at"]
OPEN_ATTRS = ["caller_id", "opened_at", "contact_type", "location", "category", "subcategory", "u_symptom",
              "impact", "urgency", "priority", "assignment_group", "assigned_to", "incident_state"]


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def main():
    d = pd.read_pickle(INTERIM / "raw_events.pkl")

    q = int((d == "?").to_numpy().sum())
    log("Missing values written as '?' instead of left empty", q,
        "Converted to null. Left as text, '?' is counted as a real category and hides how empty some columns "
        "are (cmdb_ci, vendor and rfc are over 99% '?')", "Medium")
    d = d.replace("?", np.nan)

    for c in DATES:
        d[c] = pd.to_datetime(d[c], format=DATE_FMT)
    amb = (d["opened_at"].dt.day <= 12).sum()
    log("Dates are day-first text", amb,
        "Parsed with an explicit day-first format. These events have a day of 12 or less, so default "
        "month-first parsing would have silently swapped day and month instead of failing", "High")

    for c in ["reassignment_count", "reopen_count", "sys_mod_count"]:
        d[c] = d[c].astype(int)
    for c in ["active", "made_sla", "knowledge", "u_priority_confirmation"]:
        d[c] = d[c].str.lower().eq("true")

    bad = d["incident_state"] == "-100"
    log("incident_state = '-100' (not a valid state)", bad.sum(), "Set to null; the rest of each event is kept")
    d.loc[bad, "incident_state"] = np.nan

    dup = d.duplicated().sum()
    log("Fully duplicated event rows", dup, "None found" if dup == 0 else "Dropped")
    d = d.drop_duplicates().sort_values(["number", "sys_mod_count", "sys_updated_at"]).reset_index(drop=True)
    d["event_seq"] = d.groupby("number").cumcount() + 1

    pm = d.groupby(["impact", "urgency"])["priority"].nunique().max()
    log("priority vs impact x urgency", 0 if pm == 1 else len(d),
        "Priority is fully determined by the impact x urgency matrix (no exceptions), so the model uses priority "
        "only. Using all three would count the same information three times")

    # one row per incident: attributes from the first event, outcomes from the last
    first = d.drop_duplicates("number", keep="first").set_index("number")
    last = d.drop_duplicates("number", keep="last").set_index("number")
    inc = first[OPEN_ATTRS].rename(columns={"assignment_group": "first_group", "assigned_to": "first_assignee",
                                            "incident_state": "first_state"})
    for c in ["assignment_group", "assigned_to", "made_sla", "reassignment_count", "reopen_count", "sys_mod_count",
              "resolved_at", "closed_at", "closed_code", "resolved_by", "knowledge", "u_priority_confirmation"]:
        inc[c] = last[c]
    inc = inc.rename(columns={"assignment_group": "final_group", "assigned_to": "final_assignee",
                              "sys_mod_count": "updates"})
    ev = d.groupby("number")
    inc["events"] = ev.size()
    inc["groups_touched"] = ev["assignment_group"].nunique()
    inc["ever_awaiting_user"] = ev["incident_state"].agg(lambda s: (s == "Awaiting User Info").any())
    inc["ever_awaiting_vendor"] = ev["incident_state"].agg(lambda s: (s == "Awaiting Vendor").any())
    inc["problem_linked"] = ev["problem_id"].agg(lambda s: s.notna().any())
    inc["priority_changed"] = ev["priority"].nunique() > 1
    inc["sla_flipped"] = first["made_sla"] & ~last["made_sla"]

    flips = int(inc["sla_flipped"].sum())
    log("made_sla changes during a ticket's life (true at open, false once breached)", flips,
        "The final value is the outcome. Open-time features come from the first event only, so nothing that "
        "happened after the ticket was logged (reassignments, final group, state changes) can leak into the "
        "breach model", "High")

    no_res = inc["resolved_at"].isna()
    log("Closed incidents with no resolved_at", no_res.sum(),
        "Resolution time left blank, not filled with closed_at. Tickets auto-close about 5 days after resolution, "
        "so filling would add 5 days to each", "Medium")
    inc["resolution_hours"] = (inc["resolved_at"] - inc["opened_at"]).dt.total_seconds() / 3600

    early = inc["opened_at"] < WINDOW_START
    late = inc["opened_at"] >= WINDOW_END
    log("Tickets outside the extract window", early.sum() + late.sum(),
        f"{early.sum()} opened on 29 Feb (a partial first day: Mondays usually see 400+) and {late.sum()} opened "
        "June 2016 - Feb 2017 (a trickle: the extract stops taking new tickets after May). Kept and flagged "
        "in_window = 0; volume, forecast and model use 1 March - 31 May only", "Medium")
    inc["in_window"] = (~early & ~late).astype(int)

    kn_first = inc.loc[inc["opened_at"] < "2016-03-08", "knowledge"].mean()
    kn_after = inc.loc[inc["opened_at"] >= "2016-03-21", "knowledge"].mean()
    upc_m = inc.loc[inc["opened_at"].dt.month == 3, "u_priority_confirmation"].mean()
    upc_a = inc.loc[inc["opened_at"] >= "2016-04-01", "u_priority_confirmation"].mean()
    log("Process fields change meaning in March", int(inc["knowledge"].sum()),
        f"'knowledge' is true for {kn_first:.0%} of tickets in the first week and {kn_after:.1%} after 21 March; "
        f"'u_priority_confirmation' is {upc_m:.0%} in March and {upc_a:.0%} after. These track a change in how "
        "the tool was used, not ticket behaviour, so both are excluded from the model", "Medium")

    sparse = {c: d[c].isna().mean() for c in ["cmdb_ci", "vendor", "caused_by", "rfc", "problem_id",
                                               "sys_created_at", "sys_created_by"]}
    log("Columns that are mostly empty", len(sparse),
        "; ".join(f"{k} {v:.0%} empty" for k, v in sparse.items()) + ". Dropped, except problem_id, which is kept "
        "as a yes/no flag")

    d = d.drop(columns=["cmdb_ci", "vendor", "caused_by", "rfc", "sys_created_at", "sys_created_by", "notify"])
    d.to_csv(INTERIM / "events.csv", index=False)
    inc.reset_index().to_csv(INTERIM / "incidents.csv", index=False)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "check", "rows_affected"]].to_string(index=False))
    print(f"incidents {len(inc):,}, in window {inc['in_window'].sum():,}")


if __name__ == "__main__":
    main()
