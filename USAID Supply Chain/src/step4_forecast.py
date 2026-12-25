"""Monthly shipments and value for Sep 2015 - Aug 2016.

Four methods, each tested from four starting points. The freight bill is the value forecast times the
last 12 months' freight share.
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import BACKTEST_ORIGINS, HORIZON, INTERIM, LAST_FULL_MONTH, PROCESSED, RANDOM_STATE

warnings.filterwarnings("ignore")
MODELS = ["Seasonal naive", "Trailing 12-month mean", "Trend + month", "Holt-Winters"]
SIMS = 2000


def design(dates, origin):
    d = pd.DatetimeIndex(dates)
    X = pd.DataFrame({"const": 1.0, "t": (d.year - origin.year) * 12 + (d.month - origin.month)}, index=d)
    for mth in range(2, 13):
        X[f"m{mth}"] = (d.month == mth).astype(float)
    return X


def point(name, y, future):
    if name == "Seasonal naive":
        return np.array([y[f - pd.DateOffset(years=1)] for f in future], dtype=float)
    if name == "Trailing 12-month mean":
        return np.repeat(y.iloc[-12:].mean(), len(future))
    if name == "Trend + month":
        o = y.index.min()
        return sm.OLS(y.values, design(y.index, o)).fit().predict(design(future, o)).values
    if name == "Holt-Winters":
        return ExponentialSmoothing(y.values, trend="add", damped_trend=True, seasonal="add", seasonal_periods=12,
                                    initialization_method="estimated").fit().forecast(len(future))
    raise ValueError(name)


def paths(name, y, future, rng):
    """Simulated future paths (SIMS x horizon) for the 80% monthly and total ranges."""
    h = len(future)
    if name == "Trend + month":
        o = y.index.min()
        m = sm.OLS(y.values, design(y.index, o)).fit()
        X = design(future, o).values
        beta = rng.multivariate_normal(m.params.values, m.cov_params().values, SIMS)
        noise = stats.t.rvs(m.df_resid, size=(SIMS, h), random_state=rng) * np.sqrt(m.scale)
        return beta @ X.T + noise
    if name == "Holt-Winters":
        m = ExponentialSmoothing(y.values, trend="add", damped_trend=True, seasonal="add", seasonal_periods=12,
                                 initialization_method="estimated").fit()
        return m.simulate(h, repetitions=SIMS, error="add", random_state=int(rng.integers(1e9))).T
    # simple models: one-year-ahead errors of the same rule on history, resampled by whole years
    hist = []
    for k in range(24, len(y) - 11, 12):
        tr = y.iloc[:k]
        fut = y.index[k:k + 12]
        hist.append(y.iloc[k:k + 12].values - point(name, tr, fut))
    hist = np.array(hist)
    base = point(name, y, future)
    return base + hist[rng.integers(0, len(hist), SIMS)][:, :h]


def run(series_name, y, rng):
    last_origin = y.index[-HORIZON - 1]
    origins = [last_origin - pd.DateOffset(months=3 * k) for k in range(BACKTEST_ORIGINS - 1, -1, -1)]
    rows, bt = [], []
    for name in MODELS:
        per = []
        for o in origins:
            train = y[:o]
            test = y[o + pd.DateOffset(months=1):o + pd.DateOffset(months=HORIZON)]
            p = point(name, train, test.index)
            e = test.values - p
            per.append((np.abs(e).sum() / test.sum(), p.sum() / test.sum() - 1))
            bt.append(pd.DataFrame({"series": series_name, "origin": o, "month_start": test.index, "model": name,
                                    "actual": test.values, "forecast": p}))
        per = np.array(per)
        rows.append({"series": series_name, "model": name, "wape": per[:, 0].mean(), "bias_pct": per[:, 1].mean(),
                     "wape_latest_origin": per[-1, 0], "worst_origin_wape": per[:, 0].max(), "origins": len(origins)})
    sc = pd.DataFrame(rows).sort_values("wape").reset_index(drop=True)
    best = sc.iloc[0]["model"]
    sc["selected"] = sc["model"] == best

    fut = pd.date_range(LAST_FULL_MONTH + pd.DateOffset(months=1), periods=HORIZON, freq="MS")
    mean = point(best, y, fut)
    sims = np.clip(paths(best, y, fut, rng), 0, None)
    fc = pd.DataFrame({"series": series_name, "month_start": fut, "forecast": np.clip(mean, 0, None),
                       "low": np.quantile(sims, 0.1, axis=0), "high": np.quantile(sims, 0.9, axis=0),
                       "model": best})
    tot = sims.sum(axis=1)
    total = {"series": series_name, "model": best, "forecast_total": float(np.clip(mean, 0, None).sum()),
             "low": float(np.quantile(tot, 0.1)), "high": float(np.quantile(tot, 0.9)),
             "last_12m_actual": float(y.iloc[-12:].sum()), "prior_12m_actual": float(y.iloc[-24:-12].sum())}
    return sc, pd.concat(bt), fc, total


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    mo = f["monthly"].set_index("month_start")
    rng = np.random.default_rng(RANDOM_STATE)
    out = [run("Shipments delivered", mo["shipments"].astype(float), rng),
           run("Commodity value delivered (USD)", mo["value"], rng)]
    scores = pd.concat([o[0] for o in out], ignore_index=True)
    backtest = pd.concat([o[1] for o in out], ignore_index=True)
    fc = pd.concat([o[2] for o in out], ignore_index=True)
    totals = pd.DataFrame([o[3] for o in out])

    last12 = mo.iloc[-12:]
    ratio = last12["freight_recorded"].sum() / last12["value_freight_recorded"].sum()
    val = fc[fc["series"].str.startswith("Commodity")]
    fb = val[["month_start", "forecast", "low", "high"]].copy()
    for c_ in ["forecast", "low", "high"]:
        fb[c_] = fb[c_] * ratio
    fb.insert(0, "series", "Indicative freight bill (USD)")
    fb["model"] = f"Value forecast x {ratio:.2%} freight-to-value (last 12 months)"
    fc = pd.concat([fc, fb], ignore_index=True)
    vt = totals[totals["series"].str.startswith("Commodity")].iloc[0]
    totals = pd.concat([totals, pd.DataFrame([{
        "series": "Indicative freight bill (USD)", "model": fb["model"].iloc[0],
        "forecast_total": vt["forecast_total"] * ratio, "low": vt["low"] * ratio, "high": vt["high"] * ratio,
        "last_12m_actual": np.nan, "prior_12m_actual": np.nan}])], ignore_index=True)
    totals["freight_to_value_ratio_used"] = ratio

    pd.set_option("display.width", 200)
    print(scores.round(3).to_string(index=False))
    print(totals.round(0).to_string(index=False))
    scores.to_csv(PROCESSED / "forecast_scores.csv", index=False)
    backtest.to_csv(PROCESSED / "forecast_backtest.csv", index=False)
    fc[["forecast", "low", "high"]] = fc[["forecast", "low", "high"]].round(2)
    fc.to_csv(PROCESSED / "fact_forecast.csv", index=False)
    totals.to_csv(PROCESSED / "forecast_totals.csv", index=False)


if __name__ == "__main__":
    main()
