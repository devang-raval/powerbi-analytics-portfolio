"""Write the tables that Power BI loads."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED


def main():
    f = pd.read_pickle(INTERIM / "labelled.pkl")
    s, t, sp, spr, rg, rs, p, ry = (f[k] for k in ["sales", "targets", "salesperson", "sp_region", "region",
                                                   "reseller", "product", "rep_year"])

    fs = s[["SalesOrderNumber", "OrderDate", "month_start", "fiscal_year", "fiscal_month", "month_in_quarter",
            "ProductKey", "ResellerKey", "EmployeeKey", "SalesTerritoryKey", "Quantity", "Unit Price", "list_price",
            "discount_pct", "discount_band", "Sales", "Cost", "gross_margin", "below_cost",
            "in_assigned_territory"]].rename(columns={"Unit Price": "unit_price", "Sales": "sales", "Cost": "cost"})
    fs["OrderDate"] = fs["OrderDate"].dt.date
    fs["month_start"] = fs["month_start"].dt.date
    fs.insert(0, "line_id", np.arange(1, len(fs) + 1))
    fs["discount_band_sort"] = fs["discount_band"].map({"Full price": 1, "Up to 10% off": 2, "10-25% off": 3,
                                                        "Over 25% off": 4})

    ft = t[["EmployeeKey", "EmployeeID", "TargetMonth", "Target", "fiscal_year", "fiscal_month"]].rename(
        columns={"TargetMonth": "month_start", "Target": "target"})
    ft["is_company_target"] = (ft["EmployeeKey"] == 277).astype(int)
    ft["month_start"] = ft["month_start"].dt.date

    proj = pd.read_csv(PROCESSED / "rep_fy2021_projection.csv")
    r20 = ry[ry["fiscal_year"] == 2020].set_index("EmployeeKey")
    ds = sp.copy()
    ds["role"] = np.select([ds["Title"].str.contains("Director"), ds["Title"].str.contains("Manager")],
                           ["Director", "Sales manager"], "Sales rep")
    ds["fy2020_attainment"] = ds["EmployeeKey"].map(r20["attainment"]).round(4)
    ds["fy2020_tier"] = ds["EmployeeKey"].map(r20["attainment_tier"]).fillna("No personal quota")
    ds["fy2020_target_realism"] = ds["EmployeeKey"].map(r20["target_realism"]).fillna("n/a")
    ds["fy2021_projected_attainment"] = ds["EmployeeKey"].map(proj.set_index("EmployeeKey")["projected_attainment"]).round(4)
    regions = spr.merge(rg, on="SalesTerritoryKey").groupby("EmployeeKey")["Region"].apply(lambda x: ", ".join(x))
    ds["mapped_regions"] = ds["EmployeeKey"].map(regions)
    sec = sp[["EmployeeKey", "UPN"]].copy()

    dr = rs[["ResellerKey", "Reseller", "Business Type", "City", "State-Province", "Country-Region", "first_order",
             "last_order", "orders", "sales", "margin", "usual_gap_days", "days_since_last", "next_order_due", "abc",
             "status", "annual_run_rate"]].copy()
    for c in ["first_order", "last_order", "next_order_due"]:
        dr[c] = pd.to_datetime(dr[c]).dt.date
    dr["status_sort"] = dr["status"].map({"Active": 1, "Overdue": 2, "Dormant": 3, "Never ordered": 4})

    dp = p[["ProductKey", "Product", "Standard Cost", "Color", "Subcategory", "Category", "Background Color Format",
            "Font Color Format", "list_price", "list_margin_pct", "margin_tier", "sold"]].rename(
        columns={"Standard Cost": "standard_cost"})
    dp["list_margin_pct"] = dp["list_margin_pct"].round(4)
    dp["margin_tier_sort"] = dp["margin_tier"].map({"Loss at list price": 1, "Thin (0-10%)": 2, "Healthy (10%+)": 3,
                                                    "Not sold": 4})

    out = {"fact_sales": fs, "fact_target": ft, "dim_salesperson": ds, "dim_salesperson_security": sec,
           "bridge_salesperson_region": spr, "dim_region": rg, "dim_reseller": dr, "dim_product": dp}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<26} {len(df):>8,} rows")
    assert fs["line_id"].is_unique and dp["margin_tier_sort"].notna().all() and dr["status_sort"].notna().all()
    assert set(fs["EmployeeKey"]) <= set(ds["EmployeeKey"]) and set(ft["EmployeeKey"]) <= set(ds["EmployeeKey"])


if __name__ == "__main__":
    main()
