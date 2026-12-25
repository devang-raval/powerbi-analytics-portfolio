"""Lead forecast for the next 8 weeks and what it is worth in sales.

Uses 2018 only: volume jumped about 5x between Dec 2017 and Jan 2018.
"""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from config import (BACKTEST_DAYS, FORECAST_HORIZON_DAYS, INTERIM, PROCESSED, VALID_COHORT_START,
                    VALUE_WINDOW_DAYS)

warnings.filterwarnings("ignore")


def daily_series(lead):
    s = lead[lead["is_valid_cohort"]].groupby("first_contact_date").size()
    idx = pd.date_range(VALID_COHORT_START, s.index.max(), freq="D")
    return s.reindex(idx, fill_value=0).astype(float)


def fit_ets(train):
    return ETSModel(train, error="add", trend="add", damped_trend=True,
                    seasonal="add", seasonal_periods=7).fit(disp=False)


def candidates(train, horizon):
    """Each returns a point forecast for `horizon` days after `train` ends."""
    idx = pd.date_range(train.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    last_week = train.iloc[-7:].to_numpy()
    seasonal_naive = np.resize(last_week, horizon)

    recent = train.iloc[-28:]
    wd_mean = recent.groupby(recent.index.dayofweek).mean()
    weekday_avg = idx.dayofweek.map(wd_mean).to_numpy()

    ets = fit_ets(train).forecast(horizon).to_numpy()
    return {"Seasonal naive (repeat last week)": seasonal_naive,
            "4-week weekday average": weekday_avg,
            "ETS (damped trend + weekly seasonality)": ets}, idx


def backtest(series):
    train, test = series.iloc[:-BACKTEST_DAYS], series.iloc[-BACKTEST_DAYS:]
    preds, idx = candidates(train, BACKTEST_DAYS)
    rows, detail = [], []
    for model, p in preds.items():
        err = test.to_numpy() - p
        weekly_a = test.resample("W-SUN").sum()
        weekly_p = pd.Series(p, index=idx).resample("W-SUN").sum()
        rows.append({"model": model,
                     "wape_daily": np.abs(err).sum() / test.sum(),
                     "mape_weekly": (np.abs(weekly_a - weekly_p) / weekly_a).mean(),
                     "bias_pct": -err.sum() / test.sum(),  # + = forecast too high
                     "holdout_start": idx[0].date(), "holdout_end": idx[-1].date()})
        detail.append(pd.DataFrame({"date": idx, "model": model, "actual": test.to_numpy(), "forecast": p}))
    return pd.DataFrame(rows).sort_values("wape_daily"), pd.concat(detail)


def final_forecast(series):
    res = fit_ets(series)
    pred = res.get_prediction(start=len(series), end=len(series) + FORECAST_HORIZON_DAYS - 1)
    frame = pred.summary_frame(alpha=0.20)  # 80% interval
    idx = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=FORECAST_HORIZON_DAYS, freq="D")
    fc = pd.DataFrame({"date": idx, "forecast": frame["mean"].to_numpy(),
                       "forecast_low": frame["pi_lower"].to_numpy(), "forecast_high": frame["pi_upper"].to_numpy()})
    fc[["forecast", "forecast_low", "forecast_high"]] = fc[["forecast", "forecast_low", "forecast_high"]].clip(lower=0)
    hist = pd.DataFrame({"date": series.index, "actual": series.to_numpy(),
                         "fitted": res.fittedvalues.to_numpy()})
    return pd.concat([hist, fc], ignore_index=True)


def pipeline_value(lead, seller, fc):
    """Turn the lead forecast into expected wins and 90-day GMV by channel."""
    valid = lead[lead["is_valid_cohort"]]
    recent = valid[valid["first_contact_date"] >= valid["first_contact_date"].max() - pd.Timedelta(days=55)]
    mix = recent["origin_name"].value_counts(normalize=True)
    conv = valid.groupby("origin_name")["is_won"].mean()

    rated = seller[seller["has_full_window"]]
    cap = rated["gmv_90d"].quantile(0.99)  # one seller sold R$78k, so cap it
    value_per_win = rated["gmv_90d"].clip(upper=cap).mean()
    activation = (rated["gmv_90d"] > 0).mean()

    fc = fc[fc["forecast"].notna()].copy()
    fc["week_start"] = fc["date"] - pd.to_timedelta(fc["date"].dt.dayofweek, unit="D")
    weekly = fc.groupby("week_start")[["forecast", "forecast_low", "forecast_high"]].sum().reset_index()

    rows = []
    for _, w in weekly.iterrows():
        for origin, share in mix.items():
            for scenario, col in [("Low", "forecast_low"), ("Base", "forecast"), ("High", "forecast_high")]:
                leads = w[col] * share
                wins = leads * conv.get(origin, 0)
                rows.append({"week_start": w["week_start"], "origin_name": origin, "scenario": scenario,
                             "expected_leads": leads, "expected_wins": wins,
                             "expected_active_sellers": wins * activation,
                             "expected_gmv_90d": wins * value_per_win})
    assumptions = pd.DataFrame([
        {"assumption": "Channel mix", "value": "Share of leads in the last 8 weeks of data, by origin"},
        {"assumption": "Conversion by channel", "value": "Won / leads for Jan-May 2018 cohorts"},
        {"assumption": "Seller activation (sold in first 90 days)", "value": f"{activation:.1%}"},
        {"assumption": "90-day GMV per won deal", "value": f"R$ {value_per_win:,.0f} (capped at 99th pct R$ {cap:,.0f})"},
        {"assumption": "Scenario band", "value": "Low / High use the 80% prediction interval on daily lead volume, summed to weeks (slightly wider than a true weekly interval)"},
        {"assumption": "Value window", "value": f"{VALUE_WINDOW_DAYS} days after won_date"},
    ])
    return pd.DataFrame(rows), assumptions


def main():
    lead = pd.read_csv(INTERIM / "feat_lead.csv", parse_dates=["first_contact_date", "won_date"])
    seller = pd.read_csv(INTERIM / "feat_seller.csv", parse_dates=["won_date"])
    series = daily_series(lead)

    scores, detail = backtest(series)
    print(scores.to_string(index=False))
    best = scores.iloc[0]["model"]
    if not best.startswith("ETS"):
        print(f"NOTE: {best} beat ETS on the holdout - review before publishing the forecast")

    fc = final_forecast(series)
    proj, assumptions = pipeline_value(lead, seller, fc)

    scores.to_csv(PROCESSED / "forecast_backtest_scores.csv", index=False)
    detail.to_csv(PROCESSED / "forecast_backtest_detail.csv", index=False)
    fc.to_csv(PROCESSED / "fact_lead_forecast.csv", index=False)
    proj.to_csv(PROCESSED / "fact_pipeline_projection.csv", index=False)
    assumptions.to_csv(PROCESSED / "projection_assumptions.csv", index=False)

    base = proj[proj["scenario"] == "Base"][["expected_leads", "expected_wins", "expected_gmv_90d"]].sum()
    print(f"\nNext {FORECAST_HORIZON_DAYS} days (base): {base.expected_leads:,.0f} leads, "
          f"{base.expected_wins:,.0f} wins, R$ {base.expected_gmv_90d:,.0f} 90-day GMV")


if __name__ == "__main__":
    main()
