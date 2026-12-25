"""Monthly revenue for the next 6 months, and customer lifetime value.

CLV is fitted on data up to 10 Jun 2011 and checked against the 26 weeks after.
"""
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from clv_models import BGNBD, GammaGamma, rfm_summary
from config import (BACKTEST_MONTHS, CLV_HOLDOUT_START, CLV_HORIZON_WEEKS, CLV_MONTHLY_DISCOUNT, FORECAST_MONTHS,
                    INTERIM, PROCESSED, SNAPSHOT_DATE)

warnings.filterwarnings("ignore")


# Monthly revenue
def monthly_series(lines):
    m = lines[lines["is_full_month"] & lines["line_type"].isin(["Sale", "Cancellation"])]
    s = m.groupby(m["invoice_ts"].dt.to_period("M"))["line_value"].sum()
    s.index = s.index.to_timestamp()
    return s


def candidates(train, horizon):
    idx = pd.date_range(train.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    last_year = np.array([train.get(d - pd.DateOffset(years=1), np.nan) for d in idx])
    recent = train.iloc[-6:]
    prior = np.array([train.get(d - pd.DateOffset(years=1), np.nan) for d in recent.index])
    growth = recent.sum() / np.nansum(prior)
    holt = ExponentialSmoothing(train, trend="add", damped_trend=True, initialization_method="estimated").fit()
    return idx, {"Seasonal naive (same month last year)": last_year,
                 "Seasonal naive x trailing 6-month YoY growth": last_year * growth,
                 "Holt damped trend (no seasonality)": holt.forecast(horizon).to_numpy()}, growth


def revenue_forecast(lines):
    s = monthly_series(lines)
    train, test = s.iloc[:-BACKTEST_MONTHS], s.iloc[-BACKTEST_MONTHS:]
    _, preds, _ = candidates(train, BACKTEST_MONTHS)
    rows = []
    for name, p in preds.items():
        err = test.to_numpy() - p
        rows.append({"model": name, "mape": float(np.mean(np.abs(err) / test.to_numpy())),
                     "wape": float(np.abs(err).sum() / test.sum()), "bias_pct": float(-err.sum() / test.sum()),
                     "abs_pct_err_p80": float(np.quantile(np.abs(err) / test.to_numpy(), 0.8))})
    scores = pd.DataFrame(rows).sort_values("mape").reset_index(drop=True)
    scores["selected"] = scores.index == 0
    best = scores.iloc[0]

    idx, final, growth = candidates(s, FORECAST_MONTHS)
    pred = final[best["model"]]
    width = best["abs_pct_err_p80"]
    fc = pd.DataFrame({"month": idx, "forecast": pred, "forecast_low": pred * (1 - width),
                       "forecast_high": pred * (1 + width), "model": best["model"]})
    hist = pd.DataFrame({"month": s.index, "actual": s.to_numpy()})
    bt = pd.DataFrame({"month": test.index, "actual": test.to_numpy(),
                       **{k: v for k, v in preds.items()}})
    print(scores.round(4).to_string(index=False))
    print(f"trailing YoY growth used: {growth - 1:+.1%}; next {FORECAST_MONTHS} months GBP {pred.sum():,.0f}")
    return scores, pd.concat([hist, fc], ignore_index=True), bt


# Customer lifetime value
def purchase_days(lines):
    s = lines[(lines["line_type"] == "Sale") & lines["customer_id"].notna()]
    d = s.assign(date=s["invoice_ts"].dt.normalize()).groupby(["customer_id", "date"])["line_value"].sum()
    return d.rename("value").reset_index()


def clv_validation(pdays):
    start = pdays["date"].min()
    cut, end = pd.Timestamp(CLV_HOLDOUT_START), pd.Timestamp(SNAPSHOT_DATE)
    weeks = (end - cut).days / 7
    cal = rfm_summary(pdays, start, cut)
    hold = pdays[(pdays["date"] >= cut) & (pdays["date"] < end)].groupby("customer_id").agg(
        actual_purchases=("date", "nunique"), actual_value=("value", "sum"))
    cal = cal.join(hold).fillna({"actual_purchases": 0, "actual_value": 0})

    bg = BGNBD().fit(cal["x"], cal["t_x"], cal["T"])
    rep = cal[(cal["x"] > 0) & (cal["monetary"] > 0)]
    gg = GammaGamma().fit(rep["x"], rep["monetary"])
    cal["pred_purchases"] = bg.expected_purchases(weeks, cal["x"], cal["t_x"], cal["T"])
    cal["pred_spend"] = gg.expected_spend(cal["x"], cal["monetary"].fillna(0))
    cal.loc[cal["x"] == 0, "pred_spend"] = gg.expected_spend(0, 0)
    cal["pred_value"] = cal["pred_purchases"] * cal["pred_spend"]

    # naive baseline: same spend as the previous half-year
    last = pdays[(pdays["date"] >= cut - pd.Timedelta(weeks=weeks)) & (pdays["date"] < cut)]
    cal["naive_value"] = last.groupby("customer_id")["value"].sum().reindex(cal.index).fillna(0)
    cal["naive_purchases"] = last.groupby("customer_id")["date"].nunique().reindex(cal.index).fillna(0)

    def top_decile_capture(pred):
        top = cal[pred.rank(ascending=False, method="first") <= len(cal) * 0.1]
        return top["actual_value"].sum() / cal["actual_value"].sum()

    summary = []
    for name, pp, pv in [("BG/NBD + Gamma-Gamma", "pred_purchases", "pred_value"),
                         ("Naive: repeat last 26 weeks", "naive_purchases", "naive_value")]:
        summary.append({
            "model": name, "customers": len(cal),
            "actual_purchases_total": cal["actual_purchases"].sum(), "pred_purchases_total": cal[pp].sum(),
            "purchases_mae": float(np.abs(cal[pp] - cal["actual_purchases"]).mean()),
            "actual_value_total": cal["actual_value"].sum(), "pred_value_total": cal[pv].sum(),
            "value_mae": float(np.abs(cal[pv] - cal["actual_value"]).mean()),
            "spearman_value": float(stats.spearmanr(cal[pv], cal["actual_value"]).statistic),
            "top_decile_capture": float(top_decile_capture(cal[pv]))})
    by_freq = (cal.assign(freq=cal["x"].clip(upper=7).astype(int))
               .groupby("freq")[["actual_purchases", "pred_purchases", "naive_purchases"]].mean().reset_index())
    params = {"r": bg.r, "alpha": bg.alpha, "a": bg.a, "b": bg.b, "p": gg.p, "q": gg.q, "v": gg.v,
              "bg_converged": bg.converged, "gg_converged": gg.converged,
              "freq_monetary_corr": float(rep[["x", "monetary"]].corr().iloc[0, 1])}
    print(pd.DataFrame(summary).round(3).to_string(index=False))
    print(by_freq.round(2).to_string(index=False))
    return pd.DataFrame(summary), by_freq, params


def clv_final(pdays):
    start, end = pdays["date"].min(), pd.Timestamp(SNAPSHOT_DATE)
    s = rfm_summary(pdays, start, end)
    bg = BGNBD().fit(s["x"], s["t_x"], s["T"])
    rep = s[(s["x"] > 0) & (s["monetary"] > 0)]
    gg = GammaGamma().fit(rep["x"], rep["monetary"])
    s["p_alive"] = bg.p_alive(s["x"], s["t_x"], s["T"])
    s["exp_purchases_26w"] = bg.expected_purchases(CLV_HORIZON_WEEKS, s["x"], s["t_x"], s["T"])
    s["exp_purchases_52w"] = bg.expected_purchases(52, s["x"], s["t_x"], s["T"])
    s["exp_order_value"] = gg.expected_spend(s["x"], s["monetary"].fillna(0))
    s.loc[s["x"] == 0, "exp_order_value"] = gg.expected_spend(0, 0)
    disc6 = 1 / (1 + CLV_MONTHLY_DISCOUNT) ** 3      # mid-point of 6 months
    disc12 = 1 / (1 + CLV_MONTHLY_DISCOUNT) ** 6
    s["clv_6m"] = s["exp_purchases_26w"] * s["exp_order_value"] * disc6
    s["clv_12m"] = s["exp_purchases_52w"] * s["exp_order_value"] * disc12
    return s.reset_index()


def main():
    lines = pd.read_pickle(INTERIM / "clean_lines.pkl")
    scores, fc, bt = revenue_forecast(lines)
    scores.to_csv(PROCESSED / "revenue_backtest_scores.csv", index=False)
    fc.to_csv(PROCESSED / "fact_monthly_revenue.csv", index=False, date_format="%Y-%m-%d")
    bt.to_csv(INTERIM / "revenue_backtest_detail.csv", index=False)

    pdays = purchase_days(lines)
    val, by_freq, params = clv_validation(pdays)
    val.to_csv(PROCESSED / "clv_validation.csv", index=False)
    by_freq.to_csv(PROCESSED / "clv_validation_by_frequency.csv", index=False)
    pd.Series(params).to_csv(INTERIM / "clv_params.csv")
    clv = clv_final(pdays)
    clv.to_pickle(INTERIM / "clv.pkl")
    print(f"\nCLV 6m total GBP {clv.clv_6m.sum():,.0f} | 12m GBP {clv.clv_12m.sum():,.0f} | "
          f"median p_alive {clv.p_alive.median():.2f}")


if __name__ == "__main__":
    main()
