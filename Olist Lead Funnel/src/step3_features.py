"""One row per lead with its deal outcome, and one row per won seller with their sales."""
import numpy as np
import pandas as pd

from config import INTERIM, ORDERS_CUTOFF, VALUE_WINDOW_DAYS


def close_speed(days):
    if pd.isna(days):
        return None
    if days <= 7:
        return "1. Within a week"
    if days <= 30:
        return "2. 8-30 days"
    if days <= 90:
        return "3. 31-90 days"
    return "4. 90+ days"


def lead_features(mql, deals):
    lead = mql.merge(deals, on="mql_id", how="left")
    lead["is_won"] = lead["seller_id"].notna()

    lead["days_to_close"] = (lead["won_date"].dt.normalize() - lead["first_contact_date"]).dt.days.clip(lower=0)
    lead["close_speed"] = lead["days_to_close"].map(close_speed)

    lead["cohort_month"] = lead["first_contact_date"].dt.to_period("M").dt.to_timestamp()
    lead["contact_weekday"] = lead["first_contact_date"].dt.day_name()
    lead["is_weekend_contact"] = lead["first_contact_date"].dt.dayofweek >= 5

    # landing page volume is known when the lead arrives
    lead["lp_lead_volume"] = lead["landing_page"].map(lead["landing_page"].value_counts())
    return lead


def seller_features(deals, sales):
    end = pd.Timestamp(ORDERS_CUTOFF)
    s = sales.merge(deals[["seller_id", "won_date"]], on="seller_id")
    s["days_since_won"] = (s["order_date"] - s["won_date"]).dt.days
    if (s["days_since_won"] < 0).any():
        raise ValueError("Found sales before the deal was won - check the seller join")

    rev = s[s["is_revenue"]]
    in_window = rev[rev["days_since_won"] <= VALUE_WINDOW_DAYS]

    seller = deals[["seller_id", "mql_id", "won_date", "sdr", "sr", "business_segment", "lead_type"]].copy()
    seller["observed_days"] = (end - seller["won_date"]).dt.days
    seller["has_full_window"] = seller["observed_days"] >= VALUE_WINDOW_DAYS

    agg = rev.groupby("seller_id").agg(first_sale=("order_date", "min"), gmv_total=("item_price", "sum"),
                                       orders_total=("order_id", "nunique"))
    win = in_window.groupby("seller_id").agg(gmv_90d=("item_price", "sum"), orders_90d=("order_id", "nunique"),
                                             items_90d=("order_item_id", "count"))
    seller = seller.merge(agg, on="seller_id", how="left").merge(win, on="seller_id", how="left")
    for c in ["gmv_total", "orders_total", "gmv_90d", "orders_90d", "items_90d"]:
        seller[c] = seller[c].fillna(0)

    seller["days_to_first_sale"] = (seller["first_sale"] - seller["won_date"]).dt.days
    seller["has_sold"] = seller["gmv_total"] > 0
    seller["avg_order_value_90d"] = np.where(seller["orders_90d"] > 0,
                                             seller["gmv_90d"] / seller["orders_90d"].replace(0, np.nan), np.nan)
    return seller


def main():
    mql = pd.read_csv(INTERIM / "clean_mql.csv", parse_dates=["first_contact_date"])
    deals = pd.read_csv(INTERIM / "clean_deals.csv", parse_dates=["won_date"])
    sales = pd.read_csv(INTERIM / "clean_sales.csv", parse_dates=["order_date"])

    lead = lead_features(mql, deals)
    seller = seller_features(deals, sales)

    lead.to_csv(INTERIM / "feat_lead.csv", index=False)
    seller.to_csv(INTERIM / "feat_seller.csv", index=False)
    print(f"leads: {len(lead):,}  won: {lead.is_won.sum():,}  sellers: {len(seller):,}  "
          f"sold anything: {seller.has_sold.sum():,}  full 90d window: {seller.has_full_window.sum():,}")


if __name__ == "__main__":
    main()
