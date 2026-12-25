"""Write the star schema that Power BI loads. The Date table is made in DAX."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED, REGION, STATE_NAME

DATE_COLS = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
             "order_delivered_customer_date", "order_estimated_delivery_date"]


def delivery_bucket(r):
    if r["delivery_outcome"] == "Not delivered (overdue)":
        return "8. Never arrived"
    if r["delivery_outcome"] not in ("On time", "Late"):
        return None
    d = r["days_vs_promise"]
    for limit, label in [(-10, "1. 10+ days early"), (-1, "2. 1-9 days early"), (0, "3. On the day"),
                         (3, "4. 1-3 days late"), (7, "5. 4-7 days late"), (14, "6. 8-14 days late")]:
        if d <= limit:
            return label
    return "7. 15+ days late"


def main():
    o = pd.read_csv(INTERIM / "labelled_orders.csv", parse_dates=DATE_COLS, low_memory=False)
    items = pd.read_csv(INTERIM / "feat_items.csv", parse_dates=["shipping_limit_date"])
    pay = pd.read_csv(INTERIM / "clean_payments.csv")
    rev = pd.read_csv(INTERIM / "clean_reviews.csv", parse_dates=["review_creation_date"])
    cust = pd.read_csv(INTERIM / "clean_customers.csv")
    sell = pd.read_csv(INTERIM / "clean_sellers.csv")
    prod = pd.read_csv(INTERIM / "clean_products.csv")

    o["delivery_bucket"] = o.apply(delivery_bucket, axis=1)
    renames = {"order_purchase_timestamp": "purchase_date", "order_approved_at": "approved_at_date",
               "order_delivered_carrier_date": "delivered_carrier_date",
               "order_delivered_customer_date": "delivered_customer_date",
               "order_estimated_delivery_date": "estimated_delivery_date"}
    for c, new in renames.items():
        o[new] = o[c].dt.normalize()
    topic_cols = [c for c in o.columns if c.startswith("topic_")]
    fact_order = o[[
        "order_id", "customer_unique_id", "purchase_date", "approved_at_date", "delivered_carrier_date",
        "delivered_customer_date", "estimated_delivery_date", "purchase_hour", "purchase_weekday", "order_status",
        "delivery_outcome", "delivery_bucket", "in_analysis_window", "is_delivery_scored", "is_late",
        "days_vs_promise", "delivery_days", "promised_days", "handling_days", "transit_days", "approval_hours",
        "missed_ship_limit", "customer_state", "main_seller_id", "main_seller_state", "main_category", "same_state",
        "distance_km", "n_items", "n_sellers", "items_value", "freight_value", "freight_ratio", "total_weight_g",
        "payment_type", "payment_installments", "review_score", "sentiment", "has_comment", "review_before_delivery",
        "mentions_strike", "late_risk_score", "late_risk_tier", "risk_sample", "is_first_order", "customer_order_seq",
        "seller_prior_late_rate"] + topic_cols].copy()
    for c in ["delivery_days", "promised_days", "handling_days", "transit_days", "approval_hours", "distance_km",
              "freight_ratio", "seller_prior_late_rate"]:
        fact_order[c] = fact_order[c].round(3)
    fact_order["main_category"] = fact_order["main_category"].fillna("No items")

    purchase = o.set_index("order_id")["purchase_date"]
    fact_item = items[["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value",
                       "shipping_limit_date", "category"]].copy()
    fact_item["purchase_date"] = fact_item["order_id"].map(purchase)
    fact_item["shipping_limit_date"] = fact_item["shipping_limit_date"].dt.normalize()

    fact_review = rev[["review_id", "order_id", "review_score", "review_creation_date", "comment", "has_comment"]].copy()
    fact_review["comment"] = fact_review["comment"].fillna("").str.replace(r"\s+", " ", regex=True).str.slice(0, 500)

    firsts = o.groupby("customer_unique_id").agg(first_order_date=("purchase_date", "min"), orders=("order_id", "size"))
    dim_customer = (cust.drop_duplicates("customer_unique_id")
                    [["customer_unique_id", "customer_city", "customer_state", "customer_region", "lat", "lng"]]
                    .merge(firsts, on="customer_unique_id", how="left"))

    sc = o[o["is_delivery_scored"]]
    sstats = sc.groupby("main_seller_id").agg(orders=("order_id", "size"), late_rate=("is_late", "mean"),
                                              avg_review=("review_score", "mean"))
    dim_seller = sell[["seller_id", "seller_city", "seller_state", "seller_region", "lat", "lng"]].merge(
        sstats, left_on="seller_id", right_index=True, how="left")
    dim_seller["seller_size_band"] = pd.cut(dim_seller["orders"].fillna(0), [-1, 9, 99, 10**6],
                                            labels=["Under 10 orders", "10-99 orders", "100+ orders"]).astype(str)

    dim_product = prod.copy()
    cats = pd.concat([fact_order["main_category"], fact_item["category"]]).dropna().unique()
    vol = fact_item.groupby("category")["order_id"].nunique()
    dim_category = pd.DataFrame({"category": sorted(cats)})
    dim_category["orders_all_time"] = dim_category["category"].map(vol).fillna(0).astype(int)
    dim_category["category_rank"] = dim_category["orders_all_time"].rank(ascending=False, method="first").astype(int)

    centre = cust.groupby("customer_state")[["lat", "lng"]].median()
    dim_state = pd.DataFrame({"state": sorted(REGION)})
    dim_state["state_name"] = dim_state["state"].map(STATE_NAME)
    dim_state["region"] = dim_state["state"].map(REGION)
    dim_state["map_label"] = dim_state["state_name"] + ", Brazil"   # for the map visual
    dim_state = dim_state.join(centre, on="state")

    # Demo logins for dynamic row-level security by region
    regions = sorted(set(REGION.values()))
    dim_region_manager = pd.DataFrame({"region": regions,
                                       "manager_email": [f"{r.lower().replace('-', '')}.manager@olist-demo.com" for r in regions]})

    # integer keys instead of the 32-char hashes, which were 70% of the file size
    keys = {}
    for natural, frames in {"order_id": ["fact_order", "fact_order_item", "fact_payment", "fact_review"],
                            "customer_unique_id": ["fact_order", "dim_customer"],
                            "seller_id": ["fact_order_item", "dim_seller"],
                            "product_id": ["fact_order_item", "dim_product"]}.items():
        keys[natural] = frames
    tables = {"fact_order": fact_order, "fact_order_item": fact_item, "fact_payment": pay,
              "fact_review": fact_review, "dim_customer": dim_customer, "dim_seller": dim_seller,
              "dim_product": dim_product}
    order_map = {k: i for i, k in enumerate(fact_order["order_id"], start=1)}
    cust_map = {k: i for i, k in enumerate(dim_customer["customer_unique_id"], start=1)}
    seller_map = {k: i for i, k in enumerate(dim_seller["seller_id"], start=1)}
    prod_map = {k: i for i, k in enumerate(dim_product["product_id"], start=1)}
    for name, df in tables.items():
        if "order_id" in df.columns:
            df.insert(0, "order_key", df["order_id"].map(order_map))
            if name != "fact_order":
                df.drop(columns="order_id", inplace=True)
        if "customer_unique_id" in df.columns:
            df.insert(1, "customer_key", df["customer_unique_id"].map(cust_map))
            df.drop(columns="customer_unique_id", inplace=True)
        if "seller_id" in df.columns:
            df.insert(1, "seller_key", df["seller_id"].map(seller_map))
            df.drop(columns="seller_id", inplace=True)
        if "product_id" in df.columns:
            df.insert(1, "product_key", df["product_id"].map(prod_map))
            df.drop(columns="product_id", inplace=True)
    fact_order.insert(2, "main_seller_key", fact_order["main_seller_id"].map(seller_map).astype("Int64"))
    fact_order.drop(columns="main_seller_id", inplace=True)
    flag_cols = [c for c in fact_order.columns if c.startswith("topic_")] + ["mentions_strike"]
    fact_order[flag_cols] = fact_order[flag_cols].fillna(False).astype(int)

    out = {"fact_order": fact_order, "fact_order_item": fact_item, "fact_payment": pay, "fact_review": fact_review,
           "dim_customer": dim_customer, "dim_seller": dim_seller, "dim_product": dim_product,
           "dim_category": dim_category, "dim_state": dim_state, "dim_region_manager": dim_region_manager}
    int_cols = ["order_key", "customer_key", "seller_key", "product_key", "main_seller_key", "purchase_hour", "days_vs_promise", "n_items", "n_sellers", "payment_installments", "review_score",
                "customer_order_seq", "orders", "order_item_id", "payment_sequential", "product_photos_qty"]
    for name, df in out.items():
        for c in int_cols:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c]).astype("Int64")
        df.to_csv(PROCESSED / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name:<20} {len(df):>8,} rows")

    assert fact_order["order_key"].is_unique
    assert fact_order["customer_key"].notna().all()
    assert fact_order["customer_state"].isin(dim_state["state"]).all()
    assert fact_item["seller_key"].notna().all() and fact_item["product_key"].notna().all()
    assert fact_order["main_category"].isin(dim_category["category"]).all()


if __name__ == "__main__":
    main()
