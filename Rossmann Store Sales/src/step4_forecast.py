"""Daily sales forecast for 856 stores, 6 weeks ahead.

One gradient boosting model for all stores, tested on the last 6 weeks against two simple baselines.
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from config import BACKTEST_START, INTERIM, PROCESSED

warnings.filterwarnings("ignore")

NUMERIC = ["DayOfWeek", "Promo", "SchoolHoliday", "year", "month", "day", "week_of_year", "day_of_year",
           "days_to_christmas", "promo2_active", "promo_run_day", "competitor_open", "competitor_months_open",
           "log_competitor_distance", "days_since_holiday", "days_until_holiday", "days_since_closure",
           "days_until_closure", "store_log_sales", "store_log_customers", "store_dow_log_sales",
           "store_promo_lift", "store_sunday_open"]
CATEGORICAL = ["StoreType", "Assortment", "StateHoliday"]


def store_encodings(hist):
    """Store averages from the training window only."""
    h = hist[hist["is_open_day_valid"]].assign(ls=lambda d: np.log1p(d["Sales"]), lc=lambda d: np.log1p(d["Customers"]))
    base = h.groupby("Store").agg(store_log_sales=("ls", "mean"), store_log_customers=("lc", "mean"))
    dow = h.groupby(["Store", "DayOfWeek"])["ls"].mean().rename("store_dow_log_sales").reset_index()
    wk = h[h["DayOfWeek"] <= 5]
    lift = (wk[wk["Promo"] == 1].groupby("Store")["ls"].mean() - wk[wk["Promo"] == 0].groupby("Store")["ls"].mean())
    base["store_promo_lift"] = lift
    base["store_sunday_open"] = h[h["DayOfWeek"] == 7].groupby("Store").size().reindex(base.index).fillna(0).gt(0).astype(int)
    return base.reset_index(), dow


def design(panel, enc, dow):
    X = panel.merge(enc, on="Store", how="left").merge(dow, on=["Store", "DayOfWeek"], how="left")
    X["store_dow_log_sales"] = X["store_dow_log_sales"].fillna(X["store_log_sales"])
    for c in CATEGORICAL:
        X[c] = pd.Categorical(X[c].astype(str))
    return X


def fit(train):
    model = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.08, max_leaf_nodes=63, min_samples_leaf=50,
                                          l2_regularization=1.0, categorical_features="from_dtype", random_state=7)
    model.fit(train[NUMERIC + CATEGORICAL], np.log1p(train["Sales"]))
    return model


def rmspe(y, p):
    m = y > 0
    return float(np.sqrt(np.mean(((y[m] - p[m]) / y[m]) ** 2)))


def scores(name, y, p, scope="All stores"):
    return {"model": name, "scope": scope, "rmspe": rmspe(y, p), "wape": float(np.abs(y - p).sum() / y.sum()),
            "bias_pct": float((p - y).sum() / y.sum())}


def baselines(hist, hold):
    recent = hist[(hist["Date"] >= pd.Timestamp(BACKTEST_START) - pd.Timedelta(days=91)) & hist["is_open_day_valid"]]
    b1 = recent.groupby(["Store", "DayOfWeek", "Promo"])["Sales"].median().rename("b1")
    allh = hist[hist["is_open_day_valid"]].groupby(["Store", "DayOfWeek"])["Sales"].mean().rename("b2")
    out = hold.join(b1, on=["Store", "DayOfWeek", "Promo"]).join(allh, on=["Store", "DayOfWeek"])
    out["b1"] = out["b1"].fillna(out["b2"])
    return out


def main():
    panel = pd.read_pickle(INTERIM / "feat_panel.pkl")
    hist = panel[~panel["is_forecast"]]
    cut = pd.Timestamp(BACKTEST_START)

    # Backtest
    train_h, hold = hist[hist["Date"] < cut], hist[(hist["Date"] >= cut) & hist["is_open_day_valid"]]
    enc, dow = store_encodings(train_h)
    m = fit(design(train_h[train_h["is_open_day_valid"]], enc, dow))
    hold = hold.copy()
    hold["pred"] = np.expm1(m.predict(design(hold, enc, dow)[NUMERIC + CATEGORICAL]))
    hold = baselines(train_h, hold)
    y = hold["Sales"].to_numpy()
    rows = [scores("Gradient boosting (global)", y, hold["pred"].to_numpy()),
            scores("Store x weekday x promo median, last 3 months", y, hold["b1"].to_numpy()),
            scores("Store x weekday average, all history", y, hold["b2"].to_numpy())]
    for st, g in hold.groupby("StoreType"):
        rows.append(scores("Gradient boosting (global)", g["Sales"].to_numpy(), g["pred"].to_numpy(), f"Store type {st}"))
    bt = pd.DataFrame(rows)
    print(bt.round(4).to_string(index=False))

    # Interval widths from holdout errors in log space, per store type (80% band)
    hold["log_err"] = np.log1p(hold["Sales"]) - np.log1p(hold["pred"])
    band = hold.groupby("StoreType")["log_err"].quantile([0.1, 0.9]).unstack()
    store_err = hold.groupby("Store").apply(lambda g: np.abs(g["Sales"] - g["pred"]).sum() / g["Sales"].sum()
                                            ).rename("store_wape_holdout")

    # Final model on all history, forecast the real window
    enc_f, dow_f = store_encodings(hist)
    m_f = fit(design(hist[hist["is_open_day_valid"]], enc_f, dow_f))
    fc = panel[panel["is_forecast"]].copy()
    Xf = design(fc, enc_f, dow_f)
    fc["forecast"] = np.where(fc["Open"] == 1, np.expm1(m_f.predict(Xf[NUMERIC + CATEGORICAL])), 0.0)
    fc = fc.join(band, on="StoreType")
    fc["forecast_low"] = np.where(fc["Open"] == 1, fc["forecast"] * np.exp(fc[0.1]), 0.0)
    fc["forecast_high"] = np.where(fc["Open"] == 1, fc["forecast"] * np.exp(fc[0.9]), 0.0)

    importance = pd.DataFrame({"feature": NUMERIC + CATEGORICAL})
    from sklearn.inspection import permutation_importance
    sample = design(hold.sample(15000, random_state=3), enc, dow)
    pi = permutation_importance(m, sample[NUMERIC + CATEGORICAL], np.log1p(sample["Sales"]), n_repeats=3,
                                random_state=3, scoring="neg_root_mean_squared_error")
    importance["rmse_increase"] = pi.importances_mean
    importance = importance.sort_values("rmse_increase", ascending=False)

    bt.to_csv(PROCESSED / "forecast_backtest_scores.csv", index=False)
    hold[["Store", "Date", "StoreType", "Promo", "Sales", "pred", "b1"]].rename(
        columns={"Sales": "actual", "pred": "forecast", "b1": "baseline"}).to_csv(
        INTERIM / "backtest_detail.csv", index=False)
    fc[["Store", "Date", "Open", "Promo", "StateHoliday", "SchoolHoliday", "forecast", "forecast_low",
        "forecast_high"]].to_csv(INTERIM / "forecast.csv", index=False)
    store_err.reset_index().to_csv(INTERIM / "store_holdout_error.csv", index=False)
    importance.to_csv(PROCESSED / "forecast_feature_importance.csv", index=False)
    tot = fc["forecast"].sum()
    print(f"\nForecast {fc.Date.min():%d %b} - {fc.Date.max():%d %b %Y}, {fc.Store.nunique()} stores: "
          f"EUR {tot/1e6:,.1f}m (80% band {fc.forecast_low.sum()/1e6:,.1f}m - {fc.forecast_high.sum()/1e6:,.1f}m)")
    print(importance.head(8).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
