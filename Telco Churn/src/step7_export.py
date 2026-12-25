"""Write the tables that Power BI loads."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED, SERVICES, TENURE_BANDS

GROUP = {"PhoneService": "Phone", "MultipleLines": "Phone", "InternetService": "Internet",
         "OnlineSecurity": "Protective add-on", "OnlineBackup": "Protective add-on",
         "DeviceProtection": "Protective add-on", "TechSupport": "Protective add-on",
         "StreamingTV": "Streaming", "StreamingMovies": "Streaming"}
NICE = {"PhoneService": "Phone line", "MultipleLines": "Multiple lines", "InternetService": "Internet",
        "OnlineSecurity": "Online security", "OnlineBackup": "Online backup", "DeviceProtection": "Device protection",
        "TechSupport": "Tech support", "StreamingTV": "Streaming TV", "StreamingMovies": "Streaming movies"}


def main():
    d = pd.read_csv(INTERIM / "labelled_customers.csv")
    d.insert(0, "customer_key", np.arange(1, len(d) + 1))
    d["team"] = np.where(d["Contract"] == "Month-to-month", "Retention desk", "Account management")

    long = d.melt(id_vars=["customer_key"], value_vars=SERVICES, var_name="service_code", value_name="status")
    long["has_service"] = np.where(long["service_code"] == "InternetService", long["status"] != "No",
                                   long["status"] == "Yes").astype(int)
    long["service"] = long["service_code"].map(NICE)
    fact_service = long[["customer_key", "service", "status", "has_service"]]
    dim_service = pd.DataFrame({"service": list(NICE.values()), "service_group": [GROUP[k] for k in NICE],
                                "service_sort": range(1, len(NICE) + 1)})
    dim_team = pd.DataFrame({"team": ["Retention desk", "Account management"],
                             "team_email": ["retention.desk@telco-demo.com", "account.management@telco-demo.com"]})

    keep = ["customer_key", "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure", "tenure_band",
            "Contract", "PaperlessBilling", "PaymentMethod", "InternetService", "MonthlyCharges", "TotalCharges",
            "churned", "n_addons", "n_streaming", "n_services", "auto_pay", "e_check", "has_family", "price_change_pct",
            "charge_band", "charge_per_service", "churn_score", "risk_tier", "exp_revenue_12m", "p_active_in_12m",
            "value_tier", "action", "score_if_one_year", "scenario_score_drop", "team"]
    dim_customer = d[keep].copy()
    # sort keys for the bands
    dim_customer["tenure_band_sort"] = dim_customer["tenure_band"].map({b[2]: i for i, b in enumerate(TENURE_BANDS, 1)})
    dim_customer["charge_band_sort"] = dim_customer["charge_band"].map(
        {"Under $35": 1, "$35-70": 2, "$70-90": 3, "$90+": 4})
    dim_customer["risk_tier_sort"] = dim_customer["risk_tier"].map({"High": 1, "Medium": 2, "Low": 3})
    dim_customer["action_sort"] = dim_customer["action"].map(
        {"Save now": 1, "Nurture cheaply": 2, "Protect": 3, "Maintain": 4, "Already churned": 5})
    assert dim_customer[["tenure_band_sort", "charge_band_sort", "risk_tier_sort", "action_sort"]].notna().all().all()
    for c in ["churn_score", "exp_revenue_12m", "p_active_in_12m", "price_change_pct", "charge_per_service",
              "score_if_one_year", "scenario_score_drop"]:
        dim_customer[c] = dim_customer[c].round(4)

    out = {"dim_customer": dim_customer, "fact_customer_service": fact_service, "dim_service": dim_service,
           "dim_team": dim_team}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<22} {len(df):>7,} rows")
    assert dim_customer["customer_key"].is_unique and len(fact_service) == len(d) * len(SERVICES)
    assert set(fact_service["service"]) == set(dim_service["service"])


if __name__ == "__main__":
    main()
