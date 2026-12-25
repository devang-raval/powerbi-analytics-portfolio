"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd

from config import INTERIM, NON_REVENUE_STATUS, ORDERS_CUTOFF, ORIGIN_MAP, PROCESSED, VALID_COHORT_START

LOG = []


def log(table, check, rows, action, impact="Low"):
    LOG.append({"table": table, "check": check, "rows_affected": int(rows),
                "action": action, "impact": impact})


def short_codes(series, prefix, width=2):
    """Replace 32-char hashes with readable codes, ranked by volume (01 = busiest)."""
    order = series.value_counts().index
    return {h: f"{prefix}-{i:0{width}d}" for i, h in enumerate(order, start=1)}


def clean_mql(mql):
    mql["first_contact_date"] = pd.to_datetime(mql["first_contact_date"])

    n_null = mql["origin"].isna().sum()
    n_unknown = (mql["origin"] == "unknown").sum()
    mql["origin"] = mql["origin"].fillna("unknown")
    log("mql", "origin is blank", n_null, "Set to 'unknown' and grouped with existing 'unknown' as Unattributed", "High")
    log("mql", "origin already 'unknown'", n_unknown,
        "Kept as Unattributed. Not dropped: this group converts above average, so removing it would bias every channel rate",
        "High")

    unmapped = set(mql["origin"]) - set(ORIGIN_MAP)
    if unmapped:
        raise ValueError(f"New origin values need a mapping in config.ORIGIN_MAP: {unmapped}")
    mql["origin_name"] = mql["origin"].map(lambda o: ORIGIN_MAP[o][0])
    mql["channel_group"] = mql["origin"].map(lambda o: ORIGIN_MAP[o][1])

    lp_codes = short_codes(mql["landing_page_id"], "LP", 3)
    mql["landing_page"] = mql["landing_page_id"].map(lp_codes)
    one_lead_pages = (mql["landing_page"].map(mql["landing_page"].value_counts()) == 1).sum()
    log("mql", "landing_page_id is a 32-char hash", len(mql),
        f"Mapped to {len(lp_codes)} readable codes (LP-001 = highest volume)")
    log("mql", "landing pages with a single lead", one_lead_pages,
        "Kept, but their conversion is smoothed toward the average in step 5 so one lucky lead can't make a page look perfect")

    mql["is_valid_cohort"] = mql["first_contact_date"] >= VALID_COHORT_START
    log("mql", "lead arrived before deal tracking began (Dec 2017)", (~mql["is_valid_cohort"]).sum(),
        "Flagged is_valid_cohort = False. Kept for volume trends, excluded from conversion, scoring and forecasts",
        "High")
    return mql.drop(columns=["landing_page_id"]), lp_codes


def clean_deals(deals, mql):
    deals["won_date"] = pd.to_datetime(deals["won_date"])

    contact = deals["mql_id"].map(mql.set_index("mql_id")["first_contact_date"])
    early = deals["won_date"].dt.normalize() < contact
    log("deals", "won_date earlier than first_contact_date", early.sum(),
        "Kept the deal; days_to_close floored at 0 and row flagged has_date_anomaly")
    deals["has_date_anomaly"] = early

    for col in ["sdr_id", "sr_id"]:
        prefix = col.split("_")[0].upper()
        deals[col.replace("_id", "")] = deals[col].map(short_codes(deals[col], prefix))
    log("deals", "SDR and SR ids are hashes", len(deals), "Mapped to SDR-xx / SR-xx codes ranked by deals won")

    seg = deals["business_segment"]
    typo = (seg == "jewerly").sum()
    deals["business_segment"] = (seg.replace({"jewerly": "jewelry"}).fillna("unknown")
                                 .str.replace("_", " ").str.title())
    log("deals", "business_segment typo 'jewerly'", typo, "Corrected to 'jewelry'")
    log("deals", "business_segment blank", seg.isna().sum(), "Set to 'Unknown'")

    for col in ["lead_type", "business_type"]:
        log("deals", f"{col} blank", deals[col].isna().sum(), "Set to 'Unknown'")
        deals[col] = deals[col].fillna("unknown").str.replace("_", " ").str.title()

    prof = deals["lead_behaviour_profile"]
    mixed = prof.str.contains(",", na=False)
    deals["behaviour_primary"] = prof.str.split(",").str[0].str.strip().str.title().fillna("Not Profiled")
    deals["behaviour_is_mixed"] = mixed
    log("deals", "lead_behaviour_profile holds two values (e.g. 'cat, wolf')", mixed.sum(),
        "Split: first value kept as behaviour_primary, behaviour_is_mixed flag added")
    log("deals", "lead_behaviour_profile blank", prof.isna().sum(), "Set to 'Not Profiled'")

    zero_rev = (pd.to_numeric(deals["declared_monthly_revenue"]) == 0).sum()
    deals["declared_monthly_revenue"] = pd.to_numeric(deals["declared_monthly_revenue"]).replace(0, np.nan)
    log("deals", "declared_monthly_revenue = 0", zero_rev,
        "Treated as 'not declared' (NULL), not as zero revenue. Field excluded from modelling (95% empty)", "Medium")

    sparse = ["has_company", "has_gtin", "average_stock", "declared_product_catalog_size"]
    share = deals[sparse].isna().mean().min()
    log("deals", f"{', '.join(sparse)} mostly empty", int(deals[sparse].isna().all(axis=1).sum()),
        f"Kept for reference only, at least {share:.0%} blank in every column so not used in any metric")

    keep = ["mql_id", "seller_id", "sdr", "sr", "won_date", "business_segment", "lead_type", "business_type",
            "behaviour_primary", "behaviour_is_mixed", "declared_monthly_revenue", "has_date_anomaly"]
    return deals[keep]


def clean_sales(orders, items, sellers):
    orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])
    in_scope = items["seller_id"].isin(sellers)
    log("items", "order items from sellers outside the funnel", (~in_scope).sum(),
        f"Kept only items sold by the {len(sellers)} won sellers; the rest of Olist is out of scope")
    items = items[in_scope].copy()

    sales = items.merge(orders[["order_id", "order_status", "order_purchase_timestamp"]], on="order_id", how="left")
    orphan = sales["order_purchase_timestamp"].isna().sum()
    if orphan:
        raise ValueError(f"{orphan} order items have no matching order")

    late = sales["order_purchase_timestamp"] > ORDERS_CUTOFF
    log("items", "orders after 2018-08-31 (incomplete months)", late.sum(),
        "Removed; Sep-Oct 2018 hold only a handful of orders and would show as a fake collapse")
    sales = sales[~late]

    non_rev = sales["order_status"].isin(NON_REVENUE_STATUS)
    log("items", "canceled / unavailable orders", non_rev.sum(),
        "Kept with is_revenue = False so they count as orders but not as GMV", "Medium")
    sales["is_revenue"] = ~non_rev

    for c in ["price", "freight_value"]:
        sales[c] = pd.to_numeric(sales[c])
    sales = sales.rename(columns={"order_purchase_timestamp": "order_date", "price": "item_price",
                                  "freight_value": "freight"})
    return sales[["order_id", "order_item_id", "seller_id", "order_date", "order_status",
                  "item_price", "freight", "is_revenue"]]


def main():
    mql = pd.read_csv(INTERIM / "raw_mql.csv")
    deals = pd.read_csv(INTERIM / "raw_deals.csv")
    orders = pd.read_csv(INTERIM / "raw_orders.csv")
    items = pd.read_csv(INTERIM / "raw_items.csv")

    mql, lp_codes = clean_mql(mql)
    deals = clean_deals(deals, mql)
    sales = clean_sales(orders, items, set(deals["seller_id"]))

    mql.to_csv(INTERIM / "clean_mql.csv", index=False)
    deals.to_csv(INTERIM / "clean_deals.csv", index=False)
    sales.to_csv(INTERIM / "clean_sales.csv", index=False)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "table", "check", "rows_affected"]].to_string(index=False))


if __name__ == "__main__":
    main()
