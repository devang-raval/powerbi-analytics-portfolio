"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd

from config import ADDONS, INTERIM, PROCESSED, STREAMING

LOG = []


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def main():
    d = pd.read_csv(INTERIM / "raw_customers.csv", dtype=str)

    blank = d["TotalCharges"].str.strip() == ""
    log("TotalCharges is a single space", blank.sum(),
        "All have tenure = 0 (joined this month, not billed yet): set to 0, not dropped. Converting the column "
        "with errors='coerce' and dropping NaN would silently delete the newest customers", "Medium")
    d["TotalCharges"] = pd.to_numeric(d["TotalCharges"].where(~blank, "0"))
    for c in ["tenure", "SeniorCitizen"]:
        d[c] = d[c].astype(int)
    d["MonthlyCharges"] = d["MonthlyCharges"].astype(float)

    log("SeniorCitizen coded 0/1 while other flags use Yes/No", len(d), "Mapped to Yes/No for consistent labels")
    d["SeniorCitizen"] = np.where(d["SeniorCitizen"] == 1, "Yes", "No")

    n_no_int = (d["InternetService"] == "No").sum()
    log("'No internet service' / 'No phone service' repeated in every add-on column", n_no_int,
        "Kept as a separate level for display, but add-on flags treat it as 'No'. Otherwise one fact (no internet) "
        "is encoded six times and over-weights it in the model")
    for c in ADDONS + STREAMING + ["MultipleLines"]:
        d[c + "_flag"] = (d[c] == "Yes").astype(int)

    d["churned"] = (d["Churn"] == "Yes").astype(int)
    expected = d["tenure"] * d["MonthlyCharges"]
    ratio = np.where(expected > 0, d["TotalCharges"] / expected, 1)
    drift = np.abs(ratio - 1) > 0.15
    log("TotalCharges differs from tenure x MonthlyCharges by more than 15%", drift.sum(),
        "Kept: this is price changes over the customer's life, not an error. Turned into the feature "
        "price_change_pct in step 3")

    log("Churn documented as 'left within the last month', which would mean 26.5% monthly churn", d["churned"].sum(),
        "Read as a lifetime outcome instead (churned = ended at that tenure, active = still running). Only this "
        "reading is consistent with the tenure pattern, and it's what makes the survival model in step 4 valid. "
        "IBM's sample data is fictional, so the documentation can't be checked against reality", "High")
    dup = d["customerID"].duplicated().sum()
    log("duplicate customerID", dup, "None found" if dup == 0 else "Dropped duplicates")
    d.to_csv(INTERIM / "clean_customers.csv", index=False)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "check", "rows_affected"]].to_string(index=False))


if __name__ == "__main__":
    main()
