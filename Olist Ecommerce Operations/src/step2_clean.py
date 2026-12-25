"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import unicodedata

import numpy as np
import pandas as pd

from config import (BRAZIL_BOX, DATA_EXTRACT_DATE, EXTRA_TRANSLATIONS, INTERIM, PROCESSED, REGION,
                    WINDOW_END, WINDOW_START)

LOG = []


def log(table, check, rows, action, impact="Low"):
    LOG.append({"table": table, "check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def strip_accents(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode() if isinstance(s, str) else s


def read(name):
    return pd.read_csv(INTERIM / f"raw_{name}.csv")


def clean_orders():
    o = read("orders")
    ts = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
          "order_delivered_customer_date", "order_estimated_delivery_date"]
    for c in ts:
        o[c] = pd.to_datetime(o[c])

    in_window = o["order_purchase_timestamp"].between(WINDOW_START, pd.Timestamp(WINDOW_END) + pd.Timedelta(days=1))
    o["in_analysis_window"] = in_window
    log("orders", "orders outside 1 Jan 2017 - 19 Aug 2018 (sparse 2016; extract tails off from 22 Aug 2018)", (~in_window).sum(),
        "Kept, flagged in_analysis_window = False; excluded from trends, rates and forecasts. Including the tail would show a fake 70% collapse in the last week", "High")

    bad_carrier = o["order_delivered_carrier_date"] < o["order_purchase_timestamp"]
    log("orders", "handed to carrier before it was purchased", bad_carrier.sum(),
        "Carrier date set to NULL so handling time isn't negative; delivery date kept")
    o.loc[bad_carrier, "order_delivered_carrier_date"] = pd.NaT

    bad_transit = o["order_delivered_customer_date"] < o["order_delivered_carrier_date"]
    log("orders", "delivered to customer before carrier pickup", bad_transit.sum(),
        "Carrier date set to NULL; total delivery time still valid")
    o.loc[bad_transit, "order_delivered_carrier_date"] = pd.NaT

    no_date = (o["order_status"] == "delivered") & o["order_delivered_customer_date"].isna()
    log("orders", "status 'delivered' but no delivery date", no_date.sum(),
        "No delivery time can be measured; treated like an undelivered order (overdue if past its promised date)")

    open_status = o["order_status"].isin(["shipped", "invoiced", "processing", "approved", "created"])
    overdue = open_status & (o["order_estimated_delivery_date"] < DATA_EXTRACT_DATE)
    log("orders", "never delivered and already past promised date at extract", overdue.sum(),
        "Classed as 'Not delivered (overdue)' and counted as a delivery failure. Dropping them would hide the worst "
        "customer experiences and flatter recent months", "High")

    cancelled = o["order_status"].isin(["canceled", "unavailable"])
    log("orders", "canceled / unavailable", cancelled.sum(),
        "Kept for order counts, excluded from delivery metrics")

    def outcome(r):
        if r["order_status"] in ("canceled", "unavailable"):
            return "Canceled"
        if pd.notna(r["order_delivered_customer_date"]):
            late = r["order_delivered_customer_date"].normalize() > r["order_estimated_delivery_date"]
            return "Late" if late else "On time"
        if r["order_estimated_delivery_date"] < pd.Timestamp(DATA_EXTRACT_DATE):
            return "Not delivered (overdue)"
        return "In progress"

    o["delivery_outcome"] = o.apply(outcome, axis=1)
    return o


def clean_reviews():
    r = read("reviews")
    r["review_score"] = r["review_score"].astype(int)
    for c in ["review_creation_date", "review_answer_timestamp"]:
        r[c] = pd.to_datetime(r[c])

    dup_orders = r["order_id"].duplicated(keep=False)
    log("reviews", "orders with more than one review", r.loc[dup_orders, "order_id"].nunique(),
        "Kept the most recently answered review per order (customers can update a review)", "Medium")
    r = r.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")

    shared = r["review_id"].duplicated(keep=False)
    log("reviews", "same review_id attached to several orders", shared.sum(),
        "Kept on each order: one review written for a multi-order checkout applies to all of them")

    r["comment"] = (r["review_comment_title"].fillna("") + " " + r["review_comment_message"].fillna("")).str.strip()
    r["has_comment"] = r["comment"].str.len() > 0
    log("reviews", "no title and no comment text", (~r["has_comment"]).sum(),
        "Kept for score metrics; excluded from complaint-topic labelling")
    return r[["review_id", "order_id", "review_score", "review_creation_date", "review_answer_timestamp",
              "comment", "has_comment"]]


def clean_products():
    p = read("products").rename(columns={"product_name_lenght": "product_name_length",
                                         "product_description_lenght": "product_description_length"})
    log("products", "column names misspelled ('lenght')", 2, "Renamed to *_length")
    tr = read("category_translation")
    mapping = dict(zip(tr["product_category_name"], tr["product_category_name_english"]))
    missing = {c for c in p["product_category_name"].dropna().unique() if c not in mapping}
    mapping.update(EXTRA_TRANSLATIONS)
    log("products", f"categories missing from translation file: {', '.join(sorted(missing))}",
        p["product_category_name"].isin(missing).sum(), "Translated manually in config.EXTRA_TRANSLATIONS")
    log("products", "product with no category", p["product_category_name"].isna().sum(),
        "Category set to 'unknown'", "Medium")
    p["category"] = (p["product_category_name"].map(mapping).fillna("unknown").str.replace("_", " ").str.title())

    for c in ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm", "product_photos_qty"]:
        p[c] = pd.to_numeric(p[c])
    zero_w = (p["product_weight_g"] == 0).sum()
    log("products", "weight missing or 0 g", p["product_weight_g"].isna().sum() + zero_w,
        "Set to NULL (a product can't weigh 0 g); filled with category median for modelling only")
    p.loc[p["product_weight_g"] == 0, "product_weight_g"] = np.nan
    p["volume_cm3"] = p["product_length_cm"] * p["product_height_cm"] * p["product_width_cm"]
    return p[["product_id", "category", "product_weight_g", "volume_cm3", "product_photos_qty"]]


def clean_geo():
    g = read("geolocation")
    g["lat"], g["lng"] = pd.to_numeric(g["geolocation_lat"]), pd.to_numeric(g["geolocation_lng"])
    outside = ~(g["lat"].between(*BRAZIL_BOX["lat"]) & g["lng"].between(*BRAZIL_BOX["lng"]))
    log("geolocation", "coordinates outside Brazil", outside.sum(), "Removed")
    g = g[~outside]
    n_before = len(g)
    geo = g.groupby("geolocation_zip_code_prefix")[["lat", "lng"]].median().reset_index()
    geo = geo.rename(columns={"geolocation_zip_code_prefix": "zip_prefix"})
    log("geolocation", "many points per zip prefix (up to hundreds)", n_before - len(geo),
        f"Collapsed {n_before:,} points to {len(geo):,} zip prefixes using the median point (robust to stray pins)")
    return geo


def add_coords(df, zip_col, state_col, geo, who):
    df = df.merge(geo, left_on=zip_col, right_on="zip_prefix", how="left").drop(columns="zip_prefix")
    miss = df["lat"].isna()
    state_centre = df[~miss].groupby(state_col)[["lat", "lng"]].median()
    df.loc[miss, "lat"] = df.loc[miss, state_col].map(state_centre["lat"])
    df.loc[miss, "lng"] = df.loc[miss, state_col].map(state_centre["lng"])
    log(who, "zip prefix not found in geolocation table", miss.sum(),
        "Used the median location of that state, flagged geo_is_approx")
    df["geo_is_approx"] = miss
    return df


def clean_people(geo):
    c = read("customers")
    c["customer_city"] = c["customer_city"].map(strip_accents).str.title()
    c = add_coords(c, "customer_zip_code_prefix", "customer_state", geo, "customers")
    repeat = c["customer_unique_id"].value_counts()
    log("customers", "customer_id is per-order; real person is customer_unique_id",
        (repeat > 1).sum(), "Customer dimension built on customer_unique_id; these people ordered more than once")
    c["customer_region"] = c["customer_state"].map(REGION)

    s = read("sellers")
    s["seller_city"] = s["seller_city"].map(strip_accents).str.title()
    s = add_coords(s, "seller_zip_code_prefix", "seller_state", geo, "sellers")
    s["seller_region"] = s["seller_state"].map(REGION)
    return c, s


def clean_items_payments(orders):
    it = read("items")
    it["price"], it["freight_value"] = pd.to_numeric(it["price"]), pd.to_numeric(it["freight_value"])
    it["shipping_limit_date"] = pd.to_datetime(it["shipping_limit_date"])
    it["order_item_id"] = it["order_item_id"].astype(int)
    log("items", "item with free shipping (freight = 0)", (it["freight_value"] == 0).sum(),
        "Kept; valid promotional shipping")

    pay = read("payments")
    pay["payment_value"] = pd.to_numeric(pay["payment_value"])
    pay["payment_installments"] = pd.to_numeric(pay["payment_installments"]).astype(int)
    nd = pay["payment_type"] == "not_defined"
    log("payments", "payment_type 'not_defined'", nd.sum(), "Relabelled 'unknown' (all on canceled orders)")
    pay.loc[nd, "payment_type"] = "unknown"
    zero_inst = pay["payment_installments"] == 0
    log("payments", "0 installments on a card payment", zero_inst.sum(), "Set to 1")
    pay.loc[zero_inst, "payment_installments"] = 1

    paid = pay.groupby("order_id")["payment_value"].sum()
    billed = it.groupby("order_id")[["price", "freight_value"]].sum().sum(axis=1)
    diff = (paid - billed).abs()
    gap = diff[diff > 1]
    log("payments", "amount paid differs from items + freight by more than R$1", len(gap),
        "Kept; mostly card interest on installment plans. Revenue metrics use item price, not payments")
    no_items = ~orders["order_id"].isin(it["order_id"])
    log("orders", "order with no items", no_items.sum(), "Kept for status counts; no revenue")
    return it, pay


def main():
    orders = clean_orders()
    reviews = clean_reviews()
    products = clean_products()
    geo = clean_geo()
    customers, sellers = clean_people(geo)
    items, payments = clean_items_payments(orders)

    for name, df in {"orders": orders, "reviews": reviews, "products": products, "customers": customers,
                     "sellers": sellers, "items": items, "payments": payments}.items():
        df.to_csv(INTERIM / f"clean_{name}.csv", index=False)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "table", "check", "rows_affected"]].to_string(index=False))


if __name__ == "__main__":
    main()
