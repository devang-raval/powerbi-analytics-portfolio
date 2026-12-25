"""Labels per store: promo response, growth, competitor impact and how reliable its forecast is."""
import numpy as np
import pandas as pd

from config import COMPETITOR_WINDOW_WEEKS, GROWTH_BAND, INTERIM, PROCESSED


def promo_response(h):
    """Promo vs non-promo weekdays, same store. December and holiday/closure-adjacent days are excluded
    so Christmas shopping and reopening rushes aren't credited to the promo."""
    d = h[h["is_open_day_valid"] & (h["DayOfWeek"] <= 5) & (h["month"] != 12) & (h["StateHoliday"] == "0")
          & (h["days_since_closure"] > 3) & (h["days_until_closure"] > 3)].copy()
    d["ls"], d["lc"] = np.log(d["Sales"]), np.log(d["Customers"].clip(lower=1))
    d["lb"] = d["ls"] - d["lc"]  # log basket = log(sales per customer)
    g = d.groupby(["Store", "Promo"])[["ls", "lc", "lb"]].mean().unstack("Promo")
    out = pd.DataFrame({"promo_sales_lift": np.exp(g[("ls", 1)] - g[("ls", 0)]) - 1,
                        "promo_customer_lift": np.exp(g[("lc", 1)] - g[("lc", 0)]) - 1,
                        "promo_basket_lift": np.exp(g[("lb", 1)] - g[("lb", 0)]) - 1})
    q1, q2 = out["promo_sales_lift"].quantile([1 / 3, 2 / 3])
    out["promo_responder"] = np.select([out["promo_sales_lift"] >= q2, out["promo_sales_lift"] >= q1],
                                       ["High", "Medium"], "Low")
    return out


def growth(h):
    d = h[h["is_open_day_valid"] & (h["month"] <= 6)]
    by = d.groupby(["Store", "year"])["Sales"].mean().unstack()
    out = pd.DataFrame({"sales_per_day_h1_2014": by[2014], "sales_per_day_h1_2015": by[2015]})
    out["yoy_growth_h1"] = out["sales_per_day_h1_2015"] / out["sales_per_day_h1_2014"] - 1
    out["growth_tier"] = np.select([out["yoy_growth_h1"] > GROWTH_BAND, out["yoy_growth_h1"] < -GROWTH_BAND],
                                   ["Growing", "Declining"], "Stable")
    return out


def event_change(h, chain_daily, store, when, weeks):
    """Store's sales vs the chain, after vs before `when`. Weeks 0-3 after are skipped as ramp-up."""
    s = h[(h["Store"] == store) & h["is_open_day_valid"]].set_index("Date")["Sales"]
    rel = (s / chain_daily.reindex(s.index)).dropna()
    before = rel[(rel.index >= when - pd.Timedelta(weeks=weeks)) & (rel.index < when)]
    after = rel[(rel.index >= when + pd.Timedelta(weeks=4)) & (rel.index < when + pd.Timedelta(weeks=4 + weeks))]
    if len(before) < 20 or len(after) < 20:
        return np.nan
    return after.mean() / before.mean() - 1


def competitor_impact(h, stores):
    w = COMPETITOR_WINDOW_WEEKS
    start, end = h["Date"].min() + pd.Timedelta(weeks=w), h["Date"].max() - pd.Timedelta(weeks=w + 4)
    ev = stores[(~stores["comp_open_date_assumed"]) & stores["comp_open_date"].between(start, end)]
    event_stores = set(ev["Store"])
    clean = h[h["is_open_day_valid"] & ~h["Store"].isin(event_stores) & ~h["is_gap_store"]]
    chain_daily = clean.groupby("Date")["Sales"].mean()

    rows = [{"Store": r.Store, "competitor_opened": r.comp_open_date,
             "competitor_distance_m": r.CompetitionDistance,
             "sales_change_vs_chain": event_change(h, chain_daily, r.Store, r.comp_open_date, w)} for r in ev.itertuples()]
    impact = pd.DataFrame(rows).dropna()

    # placebo: stores with no opening, at random dates
    rng = np.random.default_rng(11)
    pool = sorted(set(clean["Store"]))
    dates = pd.date_range(start, end, freq="MS")
    placebo = [event_change(h, chain_daily, rng.choice(pool), pd.Timestamp(rng.choice(dates)), w) for _ in range(400)]
    placebo = pd.Series(placebo).dropna()
    lo, hi = placebo.quantile([0.05, 0.95])

    def label(x):
        if x < min(lo, -0.10):
            return "Lost >10%"
        if x < lo:
            return "Lost (beyond normal noise)"
        if x > hi:
            return "Gained (beyond normal noise)"
        return "Within normal noise"
    impact["competitor_impact"] = impact["sales_change_vs_chain"].map(label)
    summary = {"events": len(impact), "placebo_runs": len(placebo), "placebo_p05": lo, "placebo_p95": hi,
               "median_change_events": impact["sales_change_vs_chain"].median(),
               "median_change_placebo": placebo.median(),
               "share_events_below_p05": (impact["sales_change_vs_chain"] < lo).mean()}
    return impact, placebo, summary


def main():
    panel = pd.read_pickle(INTERIM / "feat_panel.pkl")
    h = panel[~panel["is_forecast"]]
    stores = pd.read_csv(INTERIM / "clean_store.csv", parse_dates=["comp_open_date"])
    err = pd.read_csv(INTERIM / "store_holdout_error.csv")

    pr, gr = promo_response(h), growth(h)
    impact, placebo, summary = competitor_impact(h, stores)
    err["forecast_reliability"] = pd.cut(err["store_wape_holdout"], [-1, 0.06, 0.12, 99],
                                         labels=["Reliable (<6% error)", "Fair (6-12%)", "Volatile (>12%)"]).astype(str)

    labels = (stores[["Store"]].merge(pr, left_on="Store", right_index=True, how="left")
              .merge(gr, left_on="Store", right_index=True, how="left")
              .merge(impact, on="Store", how="left").merge(err, on="Store", how="left"))
    labels["competitor_impact"] = labels["competitor_impact"].fillna("No opening in window")
    labels["growth_tier"] = labels["growth_tier"].fillna("Not enough history")
    labels["forecast_reliability"] = labels["forecast_reliability"].replace("nan", "Not in forecast")

    labels.to_csv(INTERIM / "store_labels.csv", index=False)
    pd.DataFrame({"placebo_sales_change": placebo}).to_csv(PROCESSED / "competitor_placebo.csv", index=False)
    pd.Series(summary).to_csv(INTERIM / "competitor_summary.csv")
    print(labels["promo_responder"].value_counts().to_dict(), labels["growth_tier"].value_counts().to_dict())
    print(labels["competitor_impact"].value_counts().to_dict())
    print(labels["forecast_reliability"].value_counts().to_dict())
    print({k: round(float(v), 4) for k, v in summary.items()})
    print(labels[["promo_sales_lift", "promo_customer_lift", "promo_basket_lift", "yoy_growth_h1"]].describe().round(3))


if __name__ == "__main__":
    main()
