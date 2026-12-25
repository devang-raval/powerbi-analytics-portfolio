"""Daily ticket forecast for the next two weeks.

Trained on the steady-state weeks only, because the first four weeks after go-live behave differently.
Five methods are compared on the last 21 days. The 80% range is quasi-Poisson.
"""
import json
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import BRIDGES, HOLDOUT_DAYS, HOLIDAYS, HORIZON_DAYS, INTERIM, PROCESSED

warnings.filterwarnings("ignore")
WD = ["Mon", "Tue", "Wed", "Thu", "Fri"]


def design(dates, origin=None):
    dates = pd.DatetimeIndex(dates)
    s = dates.strftime("%Y-%m-%d")
    nonwork = (dates.dayofweek >= 5) | s.isin(list(HOLIDAYS))
    bridge = s.isin(list(BRIDGES)) & ~nonwork
    X = pd.DataFrame(index=dates)
    X["const"] = 1.0
    for d in WD[1:]:                                     # Monday is the reference working day
        X[d] = ((dates.day_name().str[:3] == d) & ~nonwork & ~bridge).astype(float)
    X["nonworking"] = nonwork.astype(float)
    X["bridge"] = bridge.astype(float)
    if origin is not None:                               # weeks since the start of steady state
        X["trend_weeks"] = (dates - origin).days / 7
    return X


def fit_predict(name, train, future_dates):
    y = train["opened"].astype(float)
    if name == "Seasonal naive":
        last = y.iloc[-7:].values
        return np.resize(last, len(future_dates))
    if name == "Weekday median":
        med = y.groupby(train.index.dayofweek).median()
        return med.reindex(pd.DatetimeIndex(future_dates).dayofweek).values
    if name == "Calendar GLM":
        m = sm.GLM(y, design(train.index), family=sm.families.Poisson()).fit()
        return m.predict(design(future_dates)).values
    if name == "Calendar GLM + trend":
        o = train.index.min()
        m = sm.GLM(y, design(train.index, o), family=sm.families.Poisson()).fit()
        return m.predict(design(future_dates, o)).values
    if name == "Holt-Winters":
        m = ExponentialSmoothing(y.values, seasonal="add", seasonal_periods=7, trend=None,
                                 initialization_method="estimated").fit()
        return np.clip(m.forecast(len(future_dates)), 0, None)
    raise ValueError(name)


def glm_interval(train, future_dates, trend, z=1.2816):
    """Mean and 80% range from a Poisson GLM with variance scaled by Pearson over-dispersion."""
    o = train.index.min() if trend else None
    m = sm.GLM(train["opened"].astype(float), design(train.index, o), family=sm.families.Poisson()).fit()
    phi = m.pearson_chi2 / m.df_resid
    pr = m.get_prediction(design(future_dates, o))
    mu = pr.predicted_mean
    se_mean = np.asarray(pr.se_mean) * np.sqrt(phi)
    sd = np.sqrt(phi * mu + se_mean ** 2)
    return mu, np.clip(mu - z * sd, 0, None), mu + z * sd, phi, se_mean


def main():
    meta = json.loads((INTERIM / "meta.json").read_text())
    daily = pd.read_csv(INTERIM / "daily.csv", parse_dates=["date"]).set_index("date")
    steady = daily[daily.index >= meta["steady_start"]]
    train, test = steady.iloc[:-HOLDOUT_DAYS], steady.iloc[-HOLDOUT_DAYS:]

    models = ["Seasonal naive", "Weekday median", "Calendar GLM", "Calendar GLM + trend", "Holt-Winters"]
    rows, preds = [], {}
    working = ~test["day_type"].isin(["Weekend", "Holiday", "Bridge day"])
    special = test["day_type"].isin(["Holiday", "Bridge day"])
    for m in models:
        p = fit_predict(m, train, test.index)
        preds[m] = p
        err = test["opened"].values - p
        rows.append({"model": m,
                     "wape": np.abs(err).sum() / test["opened"].sum(),
                     "mae": np.abs(err).mean(),
                     "mae_working_days": np.abs(err[working.values]).mean(),
                     "mae_holiday_bridge": np.abs(err[special.values]).mean(),
                     "bias_pct": err.sum() / test["opened"].sum() * -1})
    scores = pd.DataFrame(rows).sort_values("wape").reset_index(drop=True)
    best = scores.iloc[0]["model"]
    scores["selected"] = scores["model"] == best

    bt = test[["opened", "day_type"]].rename(columns={"opened": "actual"}).copy()
    for m in models:
        bt[m] = np.round(preds[m], 1)
    bt = bt.reset_index().melt(id_vars=["date", "actual", "day_type"], var_name="model", value_name="forecast")

    assert best.startswith("Calendar GLM"), "interval code assumes a GLM winner"
    trend = best.endswith("trend")
    _, lo_t, hi_t, _, _ = glm_interval(train, test.index, trend)
    coverage = float(((test["opened"].values >= lo_t) & (test["opened"].values <= hi_t)).mean())
    scores["holdout_80pct_coverage"] = np.where(scores["selected"], coverage, np.nan)

    future = pd.date_range(steady.index.max() + pd.Timedelta(days=1), periods=HORIZON_DAYS, freq="D")
    fc, lo, hi, phi, se = glm_interval(steady, future, trend)
    # range for the two-week total
    tot_sd = np.sqrt(phi * fc.sum() + se.sum() ** 2)
    total = {"forecast": float(fc.sum()), "low": float(fc.sum() - 1.2816 * tot_sd),
             "high": float(fc.sum() + 1.2816 * tot_sd), "overdispersion": float(phi), "holdout_coverage": coverage}
    out = pd.DataFrame({"date": future, "forecast": fc, "low": lo, "high": hi})
    s = future.strftime("%Y-%m-%d")
    out["day_type"] = np.where(s.isin(list(HOLIDAYS)), "Holiday", np.where(s.isin(list(BRIDGES)), "Bridge day",
                               np.where(future.dayofweek >= 5, "Weekend", "Working day")))

    # tickets by priority and expected breaches, from the last 4 steady weeks
    inc = pd.read_csv(INTERIM / "incident_features.csv", parse_dates=["opened_at"])
    recent = inc[(inc["period"] == "Steady state") & (inc["opened_at"] >= steady.index.max() - pd.Timedelta(days=27))]
    mix = recent.groupby("priority").agg(share=("number", "size"), breach_rate=("breached", "mean"))
    mix["share"] = mix["share"] / mix["share"].sum()
    by_p = pd.concat([pd.DataFrame({"date": out["date"], "priority": p,
                                    "expected_tickets": out["forecast"] * r["share"],
                                    "expected_breaches": out["forecast"] * r["share"] * r["breach_rate"]})
                      for p, r in mix.iterrows()], ignore_index=True)
    out["expected_breaches"] = by_p.groupby("date")["expected_breaches"].sum().values

    hist = steady[["opened", "day_type"]].reset_index().rename(columns={"opened": "actual"})
    for c in ["forecast", "low", "high", "expected_breaches"]:
        out[c] = out[c].round(2)
    by_p[["expected_tickets", "expected_breaches"]] = by_p[["expected_tickets", "expected_breaches"]].round(3)

    print(scores.round(4).to_string(index=False))
    print(f"over-dispersion {phi:.2f}, holdout coverage of 80% range {coverage:.0%}")
    scores.to_csv(PROCESSED / "forecast_backtest_scores.csv", index=False)
    bt.to_csv(PROCESSED / "forecast_backtest.csv", index=False)
    out.to_csv(PROCESSED / "fact_volume_forecast.csv", index=False)
    by_p.to_csv(PROCESSED / "fact_volume_forecast_by_priority.csv", index=False)
    mix.round(4).reset_index().to_csv(INTERIM / "recent_mix.csv", index=False)
    total["expected_breaches"] = float(out["expected_breaches"].sum())
    (INTERIM / "forecast_total.json").write_text(json.dumps(total, indent=2), encoding="utf-8")
    print(f"best: {best}; next {HORIZON_DAYS} days {total['forecast']:,.0f} tickets "
          f"(80% {total['low']:,.0f}-{total['high']:,.0f}), expected breaches {total['expected_breaches']:,.0f}")


if __name__ == "__main__":
    main()
