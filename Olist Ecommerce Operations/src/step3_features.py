"""One row per order: seller time vs carrier time, distance, basket, review and seller history.

Seller history only counts earlier orders, so the late-risk model does not see the future.
"""
import numpy as np
import pandas as pd

from config import INTERIM

DAY = 86400


def haversine_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(np.radians, [lat1, lng1, lat2, lng2])
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def basket_features(items, products, sellers, customers, orders):
    it = items.merge(products, on="product_id", how="left").merge(
        sellers[["seller_id", "seller_state", "lat", "lng"]].rename(columns={"lat": "s_lat", "lng": "s_lng"}),
        on="seller_id", how="left")
    cust = orders[["order_id", "customer_id"]].merge(customers[["customer_id", "lat", "lng"]], on="customer_id")
    it = it.merge(cust[["order_id", "lat", "lng"]], on="order_id", how="left")
    it["distance_km"] = haversine_km(it["s_lat"], it["s_lng"], it["lat"], it["lng"])

    # missing weight -> category median
    it["product_weight_g"] = it["product_weight_g"].fillna(it.groupby("category")["product_weight_g"].transform("median"))

    main = (it.sort_values("price", ascending=False).drop_duplicates("order_id")
            .set_index("order_id")[["category", "seller_id", "seller_state"]]
            .rename(columns={"category": "main_category", "seller_id": "main_seller_id",
                             "seller_state": "main_seller_state"}))
    agg = it.groupby("order_id").agg(
        n_items=("order_item_id", "count"), n_sellers=("seller_id", "nunique"), n_products=("product_id", "nunique"),
        items_value=("price", "sum"), freight_value=("freight_value", "sum"),
        total_weight_g=("product_weight_g", "sum"), distance_km=("distance_km", "max"),
        shipping_limit=("shipping_limit_date", "max"))
    return agg.join(main).reset_index()


def seller_history(df):
    """Late rate of the main seller on orders delivered before this one was bought."""
    d = df[["order_id", "main_seller_id", "order_purchase_timestamp", "order_delivered_customer_date", "is_late"]]
    d = d.dropna(subset=["main_seller_id"])
    finished = d.dropna(subset=["order_delivered_customer_date"]).sort_values("order_delivered_customer_date")
    finished = finished.assign(cum_orders=finished.groupby("main_seller_id").cumcount() + 1,
                               cum_late=finished.groupby("main_seller_id")["is_late"].cumsum())
    queries = d.sort_values("order_purchase_timestamp")
    hist = pd.merge_asof(queries, finished[["main_seller_id", "order_delivered_customer_date", "cum_orders", "cum_late"]],
                         left_on="order_purchase_timestamp", right_on="order_delivered_customer_date",
                         by="main_seller_id", direction="backward", allow_exact_matches=False,
                         suffixes=("", "_hist"))
    hist["seller_prior_orders"] = hist["cum_orders"].fillna(0)
    # smoothed toward the overall late rate, for sellers with few orders
    prior = df["is_late"].mean()
    hist["seller_prior_late_rate"] = (hist["cum_late"].fillna(0) + 10 * prior) / (hist["seller_prior_orders"] + 10)
    return hist[["order_id", "seller_prior_orders", "seller_prior_late_rate"]]


def main():
    orders = pd.read_csv(INTERIM / "clean_orders.csv", parse_dates=[
        "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
        "order_delivered_customer_date", "order_estimated_delivery_date"])
    items = pd.read_csv(INTERIM / "clean_items.csv", parse_dates=["shipping_limit_date"])
    products = pd.read_csv(INTERIM / "clean_products.csv")
    customers = pd.read_csv(INTERIM / "clean_customers.csv")
    sellers = pd.read_csv(INTERIM / "clean_sellers.csv")
    reviews = pd.read_csv(INTERIM / "clean_reviews.csv", parse_dates=["review_creation_date", "review_answer_timestamp"])
    payments = pd.read_csv(INTERIM / "clean_payments.csv")

    o = orders.merge(customers[["customer_id", "customer_unique_id", "customer_state", "customer_region",
                                "customer_city"]], on="customer_id", how="left")
    o = o.merge(basket_features(items, products, sellers, customers, orders), on="order_id", how="left")

    p, a, c = o["order_purchase_timestamp"], o["order_approved_at"], o["order_delivered_carrier_date"]
    d, e = o["order_delivered_customer_date"], o["order_estimated_delivery_date"]
    o["approval_hours"] = (a - p).dt.total_seconds() / 3600
    o["handling_days"] = (c - p).dt.total_seconds() / DAY          # seller's part
    o["transit_days"] = (d - c).dt.total_seconds() / DAY           # carrier's part
    o["delivery_days"] = (d - p).dt.total_seconds() / DAY
    o["promised_days"] = (e - p).dt.total_seconds() / DAY
    o["days_vs_promise"] = (d.dt.normalize() - e).dt.days           # + = late, - = early
    o["is_late"] = o["delivery_outcome"].isin(["Late", "Not delivered (overdue)"])
    o["is_delivery_scored"] = o["delivery_outcome"].isin(["On time", "Late", "Not delivered (overdue)"])
    o["missed_ship_limit"] = (c > o["shipping_limit"]) & c.notna()
    o["freight_ratio"] = o["freight_value"] / o["items_value"]
    o["same_state"] = o["customer_state"] == o["main_seller_state"]

    o["purchase_date"] = p.dt.normalize()
    o["purchase_month"] = p.dt.month
    o["purchase_weekday"] = p.dt.day_name()
    o["purchase_hour"] = p.dt.hour

    first = o.groupby("customer_unique_id")["order_purchase_timestamp"].transform("min")
    o["is_first_order"] = o["order_purchase_timestamp"] == first
    o["customer_order_seq"] = o.groupby("customer_unique_id")["order_purchase_timestamp"].rank(method="first").astype(int)

    main_pay = (payments.sort_values("payment_value", ascending=False).drop_duplicates("order_id")
                .set_index("order_id")[["payment_type", "payment_installments"]])
    o = o.join(main_pay, on="order_id")

    o = o.merge(seller_history(o), on="order_id", how="left")
    o = o.merge(reviews[["order_id", "review_score", "review_creation_date", "comment", "has_comment"]],
                on="order_id", how="left")
    o["review_before_delivery"] = o["review_creation_date"] < o["order_delivered_customer_date"].dt.normalize()

    o.to_csv(INTERIM / "feat_orders.csv", index=False)
    items.merge(products, on="product_id", how="left").to_csv(INTERIM / "feat_items.csv", index=False)
    s = o[o["is_delivery_scored"]]
    print(f"orders {len(o):,} | scored {len(s):,} | late+overdue {s.is_late.mean():.2%} | "
          f"median distance {o.distance_km.median():.0f} km | missed ship limit {s.missed_ship_limit.mean():.1%}")


if __name__ == "__main__":
    main()
