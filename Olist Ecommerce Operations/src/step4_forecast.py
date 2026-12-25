"""Weekly order forecast, in total and for the top categories.

Three methods per series, scored on the last 8 weeks. There is not enough history for a yearly pattern,
so Black Friday 2017 is capped before fitting.
"""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import BACKTEST_WEEKS, FORECAST_WEEKS, INTERIM, PROCESSED, TOP_CATEGORIES, WINDOW_START

warnings.filterwarnings("ignore")


def weekly_series(o):
    o = o[o["in_analysis_window"] & o["main_category"].notna()]
    top = o["main_category"].value_counts().head(TOP_CATEGORIES).index
    o = o.assign(series=np.where(o["main_category"].isin(top), o["main_category"], "All other categories"),
                 week=o["purchase_date"] - pd.to_timedelta(o["purchase_date"].dt.dayofweek, unit="D"))
    last_full_week = o["purchase_date"].max() - pd.Timedelta(days=6)  # ends on a Sunday
    o = o[(o["week"] >= WINDOW_START) & (o["week"] <= last_full_week)]
    by_cat = o.pivot_table(index="week", columns="series", values="order_id", aggfunc="count", fill_value=0)
    by_cat["All orders"] = by_cat.sum(axis=1)
    return by_cat.asfreq("W-MON", fill_value=0).astype(float)


def cap_spikes(s):
    """Cap one-off spikes (Black Friday) at 1.5x the rolling median so they don't drag the trend."""
    med = s.rolling(9, center=True, min_periods=3).median()
    capped = s.clip(upper=1.5 * med)
    return capped, (s > capped)


def models(train, horizon):
    out = {"Naive (last week)": np.repeat(train.iloc[-1], horizon),
           "4-week average": np.repeat(train.iloc[-4:].mean(), horizon)}
    ets = ExponentialSmoothing(train, trend="add", damped_trend=True, initialization_method="estimated").fit()
    out["Holt damped trend"] = ets.forecast(horizon).to_numpy()
    return out


def run_series(name, raw):
    s, spikes = cap_spikes(raw)
    train, test = s.iloc[:-BACKTEST_WEEKS], raw.iloc[-BACKTEST_WEEKS:]
    scores = []
    for model, pred in models(train, BACKTEST_WEEKS).items():
        err = test.to_numpy() - pred
        scores.append({"series": name, "model": model,
                       "wape": np.abs(err).sum() / test.sum(),
                       "bias_pct": -err.sum() / test.sum(),
                       "abs_pct_err_p80": np.quantile(np.abs(err) / test.to_numpy(), 0.8)})
    scores = pd.DataFrame(scores).sort_values("wape").reset_index(drop=True)
    scores["selected"] = scores.index == 0
    best = scores.iloc[0]

    pred = models(s, FORECAST_WEEKS)[best["model"]]
    idx = pd.date_range(s.index[-1] + pd.Timedelta(weeks=1), periods=FORECAST_WEEKS, freq="W-MON")
    # 80% band from the holdout errors, widened with sqrt(h / 4) after week 4
    h = np.arange(1, FORECAST_WEEKS + 1)
    width = best["abs_pct_err_p80"] * np.sqrt(h / (BACKTEST_WEEKS / 2)).clip(min=1)
    fc = pd.DataFrame({"week_start": idx, "series": name, "forecast": pred,
                       "forecast_low": pred * (1 - width).clip(min=0), "forecast_high": pred * (1 + width),
                       "model": best["model"]})
    hist = pd.DataFrame({"week_start": raw.index, "series": name, "actual": raw.to_numpy(),
                         "is_capped_spike": spikes.to_numpy()})
    return scores, pd.concat([hist, fc], ignore_index=True)


def main():
    o = pd.read_csv(INTERIM / "feat_orders.csv", parse_dates=["purchase_date"])
    weekly = weekly_series(o)
    all_scores, all_fc = [], []
    for name in weekly.columns:
        sc, fc = run_series(name, weekly[name])
        all_scores.append(sc)
        all_fc.append(fc)
    scores, fc = pd.concat(all_scores), pd.concat(all_fc)
    scores.to_csv(PROCESSED / "forecast_backtest_scores.csv", index=False)
    fc.to_csv(PROCESSED / "fact_order_forecast.csv", index=False)
    chosen = scores[scores["selected"]][["series", "model", "wape", "bias_pct"]]
    print(chosen.round(3).to_string(index=False))
    tot = fc[(fc.series == "All orders") & fc.forecast.notna()]
    print(f"\nNext {FORECAST_WEEKS} weeks, all orders: {tot.forecast.sum():,.0f} "
          f"({tot.forecast_low.sum():,.0f} - {tot.forecast_high.sum():,.0f})")


if __name__ == "__main__":
    main()
