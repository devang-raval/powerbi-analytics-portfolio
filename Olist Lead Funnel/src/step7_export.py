"""Write the star schema that Power BI loads. The Date table is made in DAX."""
import pandas as pd

from config import INTERIM, PROCESSED, VALUE_WINDOW_DAYS


def main():
    lead = pd.read_csv(INTERIM / "labelled_lead.csv", parse_dates=["first_contact_date", "won_date", "cohort_month"])
    seller = pd.read_csv(INTERIM / "labelled_seller.csv", parse_dates=["won_date", "first_sale"])
    sales = pd.read_csv(INTERIM / "clean_sales.csv", parse_dates=["order_date"])

    lead["won_date"] = lead["won_date"].dt.normalize()
    # Each lead row also carries what happened after it was won, so slicers work
    # without a bi-directional relationship.
    lead = lead.merge(seller[["mql_id", "has_full_window", "gmv_90d", "orders_90d", "days_to_first_sale"]],
                      on="mql_id", how="left")
    fact_lead = lead[[
        "mql_id", "first_contact_date", "cohort_month", "origin_name", "landing_page", "contact_weekday",
        "is_valid_cohort", "is_won", "won_date", "days_to_close", "close_speed", "lead_score", "lead_tier",
        "lead_status", "seller_id", "sdr", "sr", "business_segment", "lead_type", "business_type",
        "behaviour_primary", "has_date_anomaly", "value_tier", "has_full_window", "gmv_90d", "orders_90d",
        "days_to_first_sale"]]

    dim_origin = (lead.groupby(["origin_name", "channel_group"]).size().rename("leads_all_time").reset_index()
                  .sort_values("leads_all_time", ascending=False))
    dim_origin["origin_sort"] = range(1, len(dim_origin) + 1)

    dim_lp = lead.groupby("landing_page").agg(first_seen=("first_contact_date", "min"),
                                              leads_all_time=("mql_id", "size")).reset_index()
    dim_lp["page_size_band"] = pd.cut(dim_lp["leads_all_time"], [0, 9, 99, 10**6],
                                      labels=["Under 10 leads", "10-99 leads", "100+ leads"]).astype(str)

    seller["won_date"] = seller["won_date"].dt.normalize()
    dim_seller = seller[["seller_id", "mql_id", "won_date", "sr", "sdr", "business_segment", "lead_type",
                         "value_tier", "has_full_window", "observed_days", "first_sale", "days_to_first_sale",
                         "gmv_90d", "orders_90d", "gmv_total", "orders_total"]]

    reps = sorted(set(lead["sr"].dropna()))
    # demo logins for row-level security
    dim_rep = pd.DataFrame({"sr": reps, "rep_email": [f"{r.lower()}@olist-demo.com" for r in reps]})

    sales = sales.merge(seller[["seller_id", "won_date"]], on="seller_id")
    sales["days_since_won"] = (sales["order_date"] - sales["won_date"]).dt.days
    sales["in_first_90d"] = sales["days_since_won"] <= VALUE_WINDOW_DAYS
    sales["order_date"] = sales["order_date"].dt.normalize()
    fact_sales = sales.drop(columns=["won_date"])

    out = {"fact_lead": fact_lead, "fact_seller_sales": fact_sales, "dim_origin": dim_origin,
           "dim_landing_page": dim_lp, "dim_seller": dim_seller, "dim_sales_rep": dim_rep}
    int_cols = ["days_to_close", "orders_90d", "days_to_first_sale", "observed_days", "orders_total",
                "order_item_id", "days_since_won"]
    for df in out.values():
        for c in int_cols:
            if c in df.columns:
                df[c] = df[c].astype("Int64")  # writes 5, not 5.0
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name:<20} {len(df):>6,} rows")

    # check that every key has a match
    assert fact_lead["origin_name"].isin(dim_origin["origin_name"]).all()
    assert fact_lead["landing_page"].isin(dim_lp["landing_page"]).all()
    assert fact_sales["seller_id"].isin(dim_seller["seller_id"]).all()
    assert fact_lead["mql_id"].is_unique and dim_seller["seller_id"].is_unique


if __name__ == "__main__":
    main()
