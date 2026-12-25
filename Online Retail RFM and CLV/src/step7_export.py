"""Write the star schema that Power BI loads (invoice header and lines)."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED

EU = {"Austria", "Belgium", "Cyprus", "Czech Republic", "Denmark", "Finland", "France", "Germany", "Greece", "Ireland",
      "Italy", "Lithuania", "Malta", "Netherlands", "Poland", "Portugal", "Spain", "Sweden", "Unspecified (EU)"}


def main():
    lines = pd.read_pickle(INTERIM / "clean_lines.pkl")
    inv = pd.read_pickle(INTERIM / "invoices.pkl")
    cust = pd.read_pickle(INTERIM / "customers_labelled.pkl")
    prod = pd.read_pickle(INTERIM / "products_labelled.pkl")
    cohorts = pd.read_pickle(INTERIM / "cohorts.pkl")

    # dim_customer, with a Guest member so unidentified invoices still join
    dim_c = cust.rename(columns={"customer_id": "customer_key"}).drop(columns=["x", "t_x"])
    dim_c["customer_key"] = dim_c["customer_key"].astype(int)
    for col in ["first_purchase", "last_purchase"]:
        dim_c[col] = dim_c[col].dt.normalize()
    # Customers who only appear on returns or fee invoices (e.g. returning something bought before Dec 2009)
    extra_ids = sorted(set(inv["customer_id"].dropna().astype(int)) - set(dim_c["customer_key"]))
    extra = pd.DataFrame({"customer_key": extra_ids, "rfm_segment": "No purchases in window", "segment_order": 98,
                          "activity_status": "No purchases in window", "clv_tier": "No purchases in window"})
    extra["country"] = extra["customer_key"].map(inv.dropna(subset=["customer_id"]).assign(
        customer_id=lambda d: d["customer_id"].astype(int)).groupby("customer_id")["country"].first())
    print(f"customers with only returns/fees in the window: {len(extra)}")
    dim_c = pd.concat([dim_c, extra], ignore_index=True)
    guest = {c: None for c in dim_c.columns}
    guest.update({"customer_key": 0, "rfm_segment": "Guest (no customer ID)", "segment_order": 99,
                  "activity_status": "Guest (no customer ID)", "clv_tier": "Guest (no customer ID)", "country": "Mixed"})
    dim_c = pd.concat([dim_c, pd.DataFrame([guest])], ignore_index=True)

    # dim_product: every stock code that appears, labels where it's a sold product
    codes = lines.groupby("stock_code").agg(description=("description", "first"),
                                            line_type_main=("line_type", lambda s: s.value_counts().index[0]))
    dim_p = codes.join(prod.set_index("stock_code").drop(columns="description"), how="left").reset_index()
    dim_p["is_merchandise"] = dim_p["abc_class"].notna()
    dim_p["abc_class"] = dim_p["abc_class"].fillna("Not merchandise")
    dim_p.insert(0, "product_key", np.arange(1, len(dim_p) + 1))
    pk = dim_p.set_index("stock_code")["product_key"]

    # facts
    inv = inv.sort_values("invoice_ts").reset_index(drop=True)
    inv.insert(0, "invoice_key", np.arange(1, len(inv) + 1))
    ik = inv.set_index("invoice")["invoice_key"]
    fact_inv = inv.assign(invoice_date=inv["invoice_ts"].dt.normalize(), invoice_hour=inv["invoice_ts"].dt.hour,
                          customer_key=inv["customer_id"].fillna(0).astype(int))[[
        "invoice_key", "invoice", "invoice_date", "invoice_hour", "customer_key", "country", "is_cancellation",
        "lines", "units", "merchandise_value", "fees_value"]].rename(columns={"invoice": "invoice_no"})

    keep = lines[lines["invoice"].isin(ik.index)]
    fact_line = pd.DataFrame({"invoice_key": keep["invoice"].map(ik).to_numpy(),
                              "product_key": keep["stock_code"].map(pk).to_numpy(),
                              "line_type": keep["line_type"].to_numpy(), "quantity": keep["quantity"].to_numpy(),
                              "unit_price": keep["unit_price"].round(2).to_numpy(),
                              "line_value": keep["line_value"].round(2).to_numpy()})
    other = lines[~lines["invoice"].isin(ik.index)]
    print(f"lines not on a sales/cancellation invoice (write-offs, adjustments, reversed): {len(other):,} "
          "- kept out of the model, documented in the DQ log")

    countries = sorted(set(fact_inv["country"]))
    dim_country = pd.DataFrame({"country": countries})
    dim_country["market"] = np.where(dim_country["country"] == "United Kingdom", "UK",
                                     np.where(dim_country["country"].isin(EU), "EU", "Rest of world"))
    dim_country["sales_team"] = np.where(dim_country["market"] == "UK", "UK Team", "International Team")
    dim_team = pd.DataFrame({"sales_team": ["UK Team", "International Team"],
                             "team_email": ["uk.team@retail-demo.com", "international.team@retail-demo.com"]})

    fact_cohort = cohorts.rename(columns={"cohort": "cohort_month"})
    fact_cohort["cohort_month"] = pd.to_datetime(fact_cohort["cohort_month"] + "-01")

    out = {"fact_invoice": fact_inv, "fact_invoice_line": fact_line, "fact_cohort": fact_cohort,
           "dim_customer": dim_c, "dim_product": dim_p, "dim_country": dim_country, "dim_sales_team": dim_team}
    for name, df in out.items():
        for c in df.columns:
            if df[c].dtype == bool:
                df[c] = df[c].astype(int)
            elif df[c].dtype == float:
                df[c] = df[c].round(4)
        df.to_csv(PROCESSED / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name:<18} {len(df):>9,} rows")

    assert fact_inv["invoice_key"].is_unique and fact_inv["customer_key"].isin(dim_c["customer_key"]).all()
    assert fact_line["product_key"].notna().all() and fact_line["invoice_key"].notna().all()
    assert fact_inv["country"].isin(dim_country["country"]).all()
    net = fact_line.loc[fact_line["line_type"].isin(["Sale", "Cancellation"]), "line_value"].sum()
    print(f"merchandise net sales in model: GBP {net:,.2f}")


if __name__ == "__main__":
    main()
