"""Fiscal calendar, list price, discount and margin per sales line; order gaps per reseller; actual vs target per rep and month."""
import numpy as np
import pandas as pd

from config import AS_OF, FY_START_MONTH, INTERIM


def fiscal(d):
    fy = np.where(d.dt.month >= FY_START_MONTH, d.dt.year + 1, d.dt.year)
    fm = (d.dt.month - FY_START_MONTH) % 12 + 1
    return fy, fm


def main():
    c = pd.read_pickle(INTERIM / "clean.pkl")
    s, t, p, rs = c["sales"], c["targets"], c["product"], c["reseller"]

    s["month_start"] = s["OrderDate"].dt.to_period("M").dt.to_timestamp()
    s["fiscal_year"], s["fiscal_month"] = fiscal(s["OrderDate"])
    s["month_in_quarter"] = (s["OrderDate"].dt.month - 1) % 3 + 1
    s["list_price"] = s.groupby("ProductKey")["Unit Price"].transform("max")
    s["discount_pct"] = (1 - s["Unit Price"] / s["list_price"]).round(4)
    s["discount_band"] = pd.cut(s["discount_pct"], [-0.001, 0.005, 0.10, 0.25, 1],
                                labels=["Full price", "Up to 10% off", "10-25% off", "Over 25% off"]).astype(str)
    s["gross_margin"] = s["Sales"] - s["Cost"]
    s["below_cost"] = (s["Sales"] < s["Cost"]).astype(int)

    lp = s.groupby("ProductKey")["Unit Price"].max().rename("list_price")
    p = p.join(lp, on="ProductKey")
    p["list_margin_pct"] = (p["list_price"] - p["Standard Cost"]) / p["list_price"]
    p["sold"] = p["list_price"].notna().astype(int)

    g = s.groupby("ResellerKey")
    orders = s.drop_duplicates("SalesOrderNumber")[["ResellerKey", "OrderDate"]].sort_values("OrderDate")
    gaps = orders.groupby("ResellerKey")["OrderDate"].diff().dt.days
    rf = pd.DataFrame({"first_order": g["OrderDate"].min(), "last_order": g["OrderDate"].max(),
                       "orders": g["SalesOrderNumber"].nunique(), "sales": g["Sales"].sum(),
                       "margin": g["gross_margin"].sum(),
                       "median_gap_days": gaps.groupby(orders["ResellerKey"]).median()})
    rf["days_since_last"] = (AS_OF - rf["last_order"]).dt.days
    rs = rs.join(rf, on="ResellerKey")

    t["fiscal_year"], t["fiscal_month"] = fiscal(t["TargetMonth"])
    act = s.groupby(["EmployeeKey", "month_start"])["Sales"].sum().rename("actual")
    rm = t.rename(columns={"TargetMonth": "month_start"}).set_index(["EmployeeKey", "month_start"])
    rm = rm.join(act, how="outer").reset_index()
    rm["has_actuals"] = (rm["month_start"] <= AS_OF).astype(int)
    rm.loc[rm["has_actuals"] == 1, "actual"] = rm.loc[rm["has_actuals"] == 1, "actual"].fillna(0)
    rm["fiscal_year"], rm["fiscal_month"] = fiscal(rm["month_start"])

    comp = s.groupby("month_start").agg(sales=("Sales", "sum"), orders=("SalesOrderNumber", "nunique"),
                                        margin=("gross_margin", "sum")).reset_index()

    pd.to_pickle({**c, "sales": s, "targets": t, "product": p, "reseller": rs, "rep_month": rm,
                  "company_month": comp}, INTERIM / "features.pkl")
    print(comp.tail(3).round(0).to_string(index=False))
    print(s.groupby("discount_band").agg(lines=("Sales", "size"), below=("below_cost", "mean")).round(3))
    print(p[p.sold == 1]["list_margin_pct"].describe().round(3).to_dict())
    print(rs[["orders", "median_gap_days", "days_since_last"]].describe().round(1).to_string())


if __name__ == "__main__":
    main()
