"""Invoices, RFM inputs per customer and monthly cohorts. Measured on the day after the last invoice."""
import numpy as np
import pandas as pd

from config import INTERIM, SNAPSHOT_DATE


def invoice_headers(lines):
    keep = lines[lines["line_type"].isin(["Sale", "Cancellation", "Service / fee"])]
    prod = keep["line_type"] != "Service / fee"
    h = keep.groupby("invoice").agg(
        invoice_ts=("invoice_ts", "min"), customer_id=("customer_id", "first"), country=("country", "first"),
        lines=("stock_code", lambda s: int(prod.loc[s.index].sum())),
        units=("quantity", lambda s: int(s[prod.loc[s.index]].sum())),
        merchandise_value=("line_value", lambda s: float(s[prod.loc[s.index]].sum())),
        fees_value=("line_value", lambda s: float(s[~prod.loc[s.index]].sum())))
    h["is_cancellation"] = h.index.str.startswith("C")
    return h.reset_index()


def customer_features(lines, headers):
    snap = pd.Timestamp(SNAPSHOT_DATE)
    known = lines[lines["customer_id"].notna()]
    sales = known[known["line_type"] == "Sale"]
    returns = known[known["line_type"] == "Cancellation"]
    inv = headers[headers["customer_id"].notna() & ~headers["is_cancellation"] & (headers["merchandise_value"] > 0)]

    c = inv.groupby("customer_id").agg(first_purchase=("invoice_ts", "min"), last_purchase=("invoice_ts", "max"),
                                       orders=("invoice", "nunique"), gross_sales=("merchandise_value", "sum"),
                                       avg_order_value=("merchandise_value", "mean"),
                                       avg_units_per_order=("units", "mean"))
    c["returns_value"] = -returns.groupby("customer_id")["line_value"].sum().reindex(c.index).fillna(0)
    c["net_sales"] = c["gross_sales"] - c["returns_value"]
    c["return_rate"] = (c["returns_value"] / c["gross_sales"]).clip(lower=0, upper=1)
    c["recency_days"] = (snap - c["last_purchase"]).dt.days
    c["tenure_days"] = (snap - c["first_purchase"]).dt.days
    days = inv.assign(d=inv["invoice_ts"].dt.normalize()).groupby("customer_id")["d"]
    c["active_days"] = days.nunique()
    gaps = inv.sort_values("invoice_ts").groupby("customer_id")["invoice_ts"].apply(
        lambda s: s.diff().dt.days.dropna().median() if len(s) > 1 else np.nan)
    c["median_days_between_orders"] = gaps
    c["distinct_products"] = sales.groupby("customer_id")["stock_code"].nunique()
    c["country"] = known.groupby("customer_id")["country"].agg(lambda s: s.value_counts().index[0])
    c["cohort_month"] = c["first_purchase"].dt.to_period("M").astype(str)
    return c.reset_index()


def cohort_matrix(headers):
    # full months only, December 2011 stops on the 9th
    inv = headers[headers["customer_id"].notna() & ~headers["is_cancellation"] & (headers["merchandise_value"] > 0)
                  & (headers["invoice_ts"] < "2011-12-01")].copy()
    inv["month"] = inv["invoice_ts"].dt.to_period("M")
    first = inv.groupby("customer_id")["month"].min().rename("cohort")
    inv = inv.join(first, on="customer_id")
    inv["months_since_first"] = (inv["month"] - inv["cohort"]).apply(lambda x: x.n)
    m = (inv.groupby(["cohort", "months_since_first"])["customer_id"].nunique().rename("active_customers").reset_index())
    size = m[m["months_since_first"] == 0].set_index("cohort")["active_customers"]
    m["cohort_size"] = m["cohort"].map(size)
    m["retention"] = m["active_customers"] / m["cohort_size"]
    m["cohort"] = m["cohort"].astype(str)
    return m


def main():
    lines = pd.read_pickle(INTERIM / "clean_lines.pkl")
    headers = invoice_headers(lines)
    cust = customer_features(lines, headers)
    cohorts = cohort_matrix(headers)
    headers.to_pickle(INTERIM / "invoices.pkl")
    cust.to_pickle(INTERIM / "customer_features.pkl")
    cohorts.to_pickle(INTERIM / "cohorts.pkl")
    print(f"invoices {len(headers):,} | customers {len(cust):,} | cohorts {cohorts.cohort.nunique()}")
    print(cust[["orders", "net_sales", "recency_days", "avg_order_value", "return_rate"]].describe().round(1))


if __name__ == "__main__":
    main()
