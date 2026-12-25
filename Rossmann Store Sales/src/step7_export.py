"""Write the star schema that Power BI loads. The Date table is made in DAX."""
import pandas as pd

from config import INTERIM, PROCESSED, STATE_HOLIDAY_NAME


def main():
    p = pd.read_pickle(INTERIM / "feat_panel.pkl")
    h = p[~p["is_forecast"]]
    stores = pd.read_csv(INTERIM / "clean_store.csv", parse_dates=["comp_open_date", "promo2_start"])
    labels = pd.read_csv(INTERIM / "store_labels.csv", parse_dates=["competitor_opened"])
    fc = pd.read_csv(INTERIM / "forecast.csv", parse_dates=["Date"], dtype={"StateHoliday": str})
    bt = pd.read_csv(INTERIM / "backtest_detail.csv", parse_dates=["Date"])

    daily = h[["Store", "Date", "Sales", "Customers", "Open", "Promo", "promo2_active", "StateHoliday",
               "SchoolHoliday", "is_open_day_valid"]].rename(columns={
        "Store": "store_id", "Date": "date", "Sales": "sales", "Customers": "customers", "Open": "is_open",
        "Promo": "is_promo", "StateHoliday": "holiday_code", "SchoolHoliday": "is_school_holiday",
        "is_open_day_valid": "is_valid_open_day"})
    for c in ["sales", "customers"]:
        daily[c] = daily[c].astype(int)
    daily["is_valid_open_day"] = daily["is_valid_open_day"].astype(int)

    fact_fc = fc.rename(columns={"Store": "store_id", "Date": "date", "Open": "is_open", "Promo": "is_promo",
                                 "StateHoliday": "holiday_code", "SchoolHoliday": "is_school_holiday"})
    for c in ["forecast", "forecast_low", "forecast_high"]:
        fact_fc[c] = fact_fc[c].round(0).astype(int)

    fact_bt = bt.rename(columns={"Store": "store_id", "Date": "date", "Promo": "is_promo"}).drop(columns="StoreType")
    for c in ["forecast", "baseline"]:
        fact_bt[c] = fact_bt[c].round(0)

    gap = set(h.loc[h["is_gap_store"], "Store"])
    in_fc = set(fc["Store"])
    dim = stores[["Store", "store_type", "assortment", "CompetitionDistance", "comp_open_date", "comp_open_date_assumed",
                  "has_competitor_data", "Promo2", "promo2_start", "PromoInterval"]].rename(columns={
        "Store": "store_id", "CompetitionDistance": "competitor_distance_m", "comp_open_date": "competitor_open_date",
        "Promo2": "in_promo2", "PromoInterval": "promo2_months"})
    dim["is_gap_store"] = dim["store_id"].isin(gap)
    dim["in_forecast"] = dim["store_id"].isin(in_fc)
    dim["distance_band"] = pd.cut(dim["competitor_distance_m"], [-1, 500, 2000, 10000, 10**6],
                                  labels=["Under 500 m", "500 m - 2 km", "2-10 km", "Over 10 km"]).astype(str)
    dim["distance_band"] = dim["distance_band"].replace("nan", "No competitor recorded")
    lab = labels.rename(columns={"Store": "store_id"})[[
        "store_id", "promo_sales_lift", "promo_customer_lift", "promo_basket_lift", "promo_responder",
        "sales_per_day_h1_2014", "sales_per_day_h1_2015", "yoy_growth_h1", "growth_tier", "competitor_opened",
        "sales_change_vs_chain", "competitor_impact", "store_wape_holdout", "forecast_reliability"]]
    dim = dim.merge(lab, on="store_id", how="left")
    # Demo logins for RLS: one area manager per store type
    dim["manager_email"] = "type-" + dim["store_type"].str[5].str.lower() + ".manager@rossmann-demo.com"

    dim_holiday = pd.DataFrame({"holiday_code": list(STATE_HOLIDAY_NAME), "holiday": list(STATE_HOLIDAY_NAME.values())})

    out = {"fact_daily_sales": daily, "fact_forecast": fact_fc, "fact_backtest": fact_bt,
           "dim_store": dim, "dim_holiday": dim_holiday}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name:<18} {len(df):>10,} rows")

    assert daily["store_id"].isin(dim["store_id"]).all() and fact_fc["store_id"].isin(dim["store_id"]).all()
    assert not daily.duplicated(["store_id", "date"]).any()
    assert set(daily["holiday_code"]) <= set(dim_holiday["holiday_code"])


if __name__ == "__main__":
    main()
