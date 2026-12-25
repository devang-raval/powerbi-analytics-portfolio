"""Tenure and charge bands, service counts and price change. One row per customer."""
import numpy as np
import pandas as pd

from config import ADDONS, INTERIM, STREAMING, TENURE_BANDS


def tenure_band(t):
    for lo, hi, name in TENURE_BANDS:
        if lo <= t <= hi:
            return name
    return TENURE_BANDS[-1][2]


def main():
    d = pd.read_csv(INTERIM / "clean_customers.csv")
    d["tenure_band"] = d["tenure"].map(tenure_band)
    d["n_addons"] = d[[a + "_flag" for a in ADDONS]].sum(axis=1)           # protective services
    d["n_streaming"] = d[[s + "_flag" for s in STREAMING]].sum(axis=1)
    d["has_internet"] = (d["InternetService"] != "No").astype(int)
    d["is_fiber"] = (d["InternetService"] == "Fiber optic").astype(int)
    d["auto_pay"] = d["PaymentMethod"].str.contains("automatic").astype(int)
    d["e_check"] = (d["PaymentMethod"] == "Electronic check").astype(int)
    d["has_family"] = ((d["Partner"] == "Yes") | (d["Dependents"] == "Yes")).astype(int)
    d["is_month_to_month"] = (d["Contract"] == "Month-to-month").astype(int)

    # current bill vs average bill so far, positive = price went up
    avg_hist = np.where(d["tenure"] > 0, d["TotalCharges"] / d["tenure"].clip(lower=1), d["MonthlyCharges"])
    d["avg_historical_charge"] = avg_hist
    d["price_change_pct"] = (d["MonthlyCharges"] / avg_hist - 1).clip(-0.5, 0.5)
    d["charge_band"] = pd.cut(d["MonthlyCharges"], [0, 35, 70, 90, 200],
                              labels=["Under $35", "$35-70", "$70-90", "$90+"]).astype(str)
    # Price per service: what the customer pays for each service they hold
    n_services = (d["PhoneService"] == "Yes").astype(int) + d["MultipleLines_flag"] + d["has_internet"] + d["n_addons"] + d["n_streaming"]
    d["n_services"] = n_services
    d["charge_per_service"] = d["MonthlyCharges"] / n_services.clip(lower=1)
    d.to_csv(INTERIM / "feat_customers.csv", index=False)
    print(d[["tenure", "n_addons", "n_services", "price_change_pct", "charge_per_service"]].describe().round(2))


if __name__ == "__main__":
    main()
