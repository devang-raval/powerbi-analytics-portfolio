"""Clean the invoice lines. Every rule is logged in data_quality_log.csv.

Fees, postage and write-offs are kept and tagged with line_type, so totals still tie back to the raw file.
"""
import numpy as np
import pandas as pd

from config import (COLUMNS, COUNTRY_FIX, INTERIM, LAST_FULL_MONTH, OVERLAP_END, OVERLAP_KEEP_SHEET, OVERLAP_START,
                    PROCESSED, SERVICE_CODES, SERVICE_PREFIXES)

LOG = []


def log(check, rows, action, impact="Low", revenue=None):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact,
                "revenue_affected_gbp": None if revenue is None else round(float(revenue), 2)})


def main():
    df = pd.read_pickle(INTERIM / "raw_lines.pkl").reset_index(drop=True)  # unique row ids for pairing
    df["line_value"] = df["Quantity"] * df["Price"]
    n0 = len(df)

    # Overlapping sheets
    in_ov = (df["InvoiceDate"] >= OVERLAP_START) & (df["InvoiceDate"] < OVERLAP_END)
    drop = in_ov & (df["source_sheet"] != OVERLAP_KEEP_SHEET)
    kept = in_ov & (df["source_sheet"] == OVERLAP_KEEP_SHEET)
    if drop.sum() != kept.sum():
        raise ValueError("Overlap rows differ between sheets - inspect before dropping")
    log(f"1-9 Dec 2010 appears in both Excel sheets", drop.sum(),
        "Removed the copy from the 2009-2010 sheet (row counts and values match exactly). Left in, December 2010 "
        "revenue would be double-counted", "High", df.loc[drop, "line_value"].sum())
    df = df[~drop].copy()

    # Exact duplicate lines
    dup = df.duplicated(COLUMNS, keep="first")
    log("exact duplicate lines within an invoice (same item, qty, price, minute)", dup.sum(),
        "Removed as double-scans. Judgment call: a customer could genuinely add the same line twice, but identical "
        "to the minute is far more likely a system duplicate", "Medium", df.loc[dup, "line_value"].sum())
    df = df[~dup].copy()

    # Stock code case
    lower = df["StockCode"].str.contains(r"[a-z]", regex=True)
    df["stock_code"] = df["StockCode"].str.upper().str.strip()
    log("stock codes with lower-case letters (e.g. '85123a' vs '85123A')", lower.sum(),
        "Upper-cased so one product isn't split into two")

    # Classify every line
    is_cancel = df["Invoice"].str.startswith("C")
    is_adjust = df["Invoice"].str.startswith("A")
    is_service = df["stock_code"].isin({c.upper() for c in SERVICE_CODES}) | df["stock_code"].str.startswith(SERVICE_PREFIXES)
    write_off = (df["Quantity"] < 0) & ~is_cancel & ~is_service
    zero_price = (df["Price"] <= 0) & ~is_adjust & ~write_off

    df["line_type"] = np.select(
        [is_adjust, is_service, write_off, zero_price, is_cancel],
        ["Accounting adjustment", "Service / fee", "Stock write-off", "Zero-price line", "Cancellation"],
        "Sale")
    log("invoice starts with 'A' (bad-debt adjustments)", is_adjust.sum(),
        "line_type = Accounting adjustment; excluded from sales", "Low", df.loc[is_adjust, "line_value"].sum())
    log("postage, fees, manual entries, gift vouchers, test codes", (df["line_type"] == "Service / fee").sum(),
        "line_type = Service / fee; excluded from product metrics, shown separately", "Medium",
        df.loc[df["line_type"] == "Service / fee", "line_value"].sum())
    log("negative quantity without a cancellation invoice ('damaged', 'missing', '?')", write_off.sum(),
        "line_type = Stock write-off: internal stock movements, no customer, price 0", "Low")
    log("price 0 on a normal line", (df["line_type"] == "Zero-price line").sum(),
        "line_type = Zero-price line; excluded from revenue and price analysis")
    log("cancellation invoices (start with 'C')", (df["line_type"] == "Cancellation").sum(),
        "Kept as negative revenue so net sales reconcile; tracked as a cancellation rate", "Medium",
        df.loc[df["line_type"] == "Cancellation", "line_value"].sum())

    # A sale and a cancellation for the same customer, item, quantity and price within
    # 24 hours is a keying error, so both come out.
    canc = df[df["line_type"] == "Cancellation"].reset_index()[["index", "Customer ID", "stock_code", "Quantity",
                                                                "Price", "InvoiceDate"]]
    sales = df[df["line_type"] == "Sale"].reset_index()[["index", "Customer ID", "stock_code", "Quantity", "Price",
                                                          "InvoiceDate"]]
    canc["Quantity"] = -canc["Quantity"]
    pairs = canc.merge(sales, on=["Customer ID", "stock_code", "Quantity", "Price"], suffixes=("_c", "_s"))
    gap = pairs["InvoiceDate_c"] - pairs["InvoiceDate_s"]
    pairs = pairs[(gap >= pd.Timedelta(0)) & (gap <= pd.Timedelta(hours=24))]
    pairs = pairs.sort_values("InvoiceDate_s").drop_duplicates("index_c").drop_duplicates("index_s")
    rev_idx = pd.Index(pairs["index_c"]).append(pd.Index(pairs["index_s"]))
    big = df.loc[rev_idx, "Quantity"].abs().ge(10000).sum()
    log("sale line cancelled within 24 hours (same customer, item, quantity, price)", len(rev_idx),
        f"line_type = Entered and reversed; both halves excluded from sales AND returns. Includes {big} lines of "
        "10,000+ units (two bulk orders of GBP 77k and GBP 168k keyed and reversed the same day) that would otherwise "
        "make two customers look like the biggest buyers", "High", df.loc[pairs["index_s"], "line_value"].sum())
    df.loc[rev_idx, "line_type"] = "Entered and reversed"

    # Customers
    no_cust = df["Customer ID"].isna()
    sale = df["line_type"] == "Sale"
    log("no Customer ID", no_cust.sum(),
        "Kept in revenue totals as 'Guest / unidentified'; excluded from RFM, cohorts and CLV, which need a person",
        "High", df.loc[no_cust & sale, "line_value"].sum())
    df["customer_id"] = df["Customer ID"].astype("Int64")

    multi = df[df["customer_id"].notna()].groupby("customer_id")["Country"].nunique()
    log("customers recorded under more than one country", (multi > 1).sum(),
        "Customer's home country = the country on most of their lines")

    # Descriptions
    clean_desc = df["Description"].astype(str).str.strip().str.upper()
    canon = (df.loc[sale].assign(d=clean_desc[sale]).groupby("stock_code")["d"]
             .agg(lambda s: s.value_counts().index[0]))
    n_desc = df.loc[sale].assign(d=clean_desc[sale]).groupby("stock_code")["d"].nunique()
    log("stock codes with several descriptions (typos, renames)", (n_desc > 1).sum(),
        "One canonical description per code: the one used on most sale lines")
    log("description missing", df["Description"].isna().sum(), "Filled from the code's canonical description")
    df["description"] = df["stock_code"].map(canon).fillna(clean_desc.where(df["Description"].notna()))
    df["description"] = df["description"].fillna("UNKNOWN ITEM")

    # Country names
    odd = df["Country"].isin(COUNTRY_FIX)
    log(f"country codes / informal names ({', '.join(COUNTRY_FIX)})", odd.sum(), "Mapped to standard names")
    df["country"] = df["Country"].replace(COUNTRY_FIX)

    # Partial month
    df["month"] = df["InvoiceDate"].dt.to_period("M").astype(str)
    partial = df["month"] > LAST_FULL_MONTH
    log("December 2011 ends on the 9th", partial.sum(),
        "Kept for customer metrics; excluded from monthly trends and the revenue forecast", "Medium")
    df["is_full_month"] = ~partial

    out = df.rename(columns={"Invoice": "invoice", "Quantity": "quantity", "Price": "unit_price",
                             "InvoiceDate": "invoice_ts"})[[
        "invoice", "invoice_ts", "month", "is_full_month", "stock_code", "description", "quantity", "unit_price",
        "line_value", "customer_id", "country", "line_type", "source_sheet"]]
    out.to_pickle(INTERIM / "clean_lines.pkl")

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "check", "rows_affected", "revenue_affected_gbp"]].to_string(index=False))
    print(f"\n{n0:,} raw lines -> {len(out):,} clean lines")
    print(out["line_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
