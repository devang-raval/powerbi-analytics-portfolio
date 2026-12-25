"""Monthly sales forecast to the end of FY2021, compared with the targets.

Four methods are tested from four starting points (Feb - May 2019), 12 months ahead each time.
The one with the lowest average WAPE is refitted on all 35 months.
The company forecast is then split by each rep's share of the last 12 months.
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import AS_OF, BACKTEST_MONTHS, FY_START_MONTH, HORIZON_END, INTERIM, PROCESSED, RANDOM_STATE

warnings.filterwarnings("ignore")


def design(dates, origin):
    d = pd.DatetimeIndex(dates)
    X = pd.DataFrame(index=d)
    X["const"] = 1.0
    X["t"] = (d.year - origin.year) * 12 + (d.month - origin.month)
    miq = (d.month - 1) % 3 + 1
    X["miq2"] = (miq == 2).astype(float)
    X["miq3"] = (miq == 3).astype(float)
    return X


def fit_predict(name, y, future, sims=False):
    """y: monthly Series indexed by month start. Returns mean (and low/high for the final fit)."""
    rng = np.random.default_rng(RANDOM_STATE)
    if name == "Seasonal naive":
        mean = np.array([y.get(f - pd.DateOffset(years=1), np.nan) if f - pd.DateOffset(years=1) in y.index
                         else y.get(f - pd.DateOffset(years=2)) for f in future], dtype=float)
        return mean, None, None
    if name == "Naive x growth":
        g = y.iloc[-12:].sum() / y.iloc[-24:-12].sum()
        base = []
        for f in future:
            k = f - pd.DateOffset(years=1)
            base.append(y[k] * g if k in y.index else y[f - pd.DateOffset(years=2)] * g * g)
        return np.array(base), None, None
    if name == "Trend + quarter rhythm":
        o = y.index.min()
        m = sm.OLS(y.values, design(y.index, o)).fit()
        pr = m.get_prediction(design(future, o)).summary_frame(alpha=0.2)
        return pr["mean"].values, pr["obs_ci_lower"].values, pr["obs_ci_upper"].values
    if name == "Holt-Winters":
        m = ExponentialSmoothing(y.values, trend="add", damped_trend=True, seasonal="mul", seasonal_periods=3,
                                 initialization_method="estimated").fit()
        mean = m.forecast(len(future))
        if not sims:
            return mean, None, None
        sim = m.simulate(len(future), repetitions=1000, error="mul", random_state=rng.integers(1e9))
        return mean, np.quantile(sim, 0.1, axis=1), np.quantile(sim, 0.9, axis=1)
    raise ValueError(name)


def total_interval(y, months, level=0.8):
    """80% range for the SUM over several future months from the trend regression (summing monthly bounds would
    overstate it: monthly errors partly cancel)."""
    from scipy import stats
    o = y.index.min()
    m = sm.OLS(y.values, design(y.index, o)).fit()
    a = design(months, o).sum(axis=0).values
    mean = float(a @ m.params.values)
    var = float(a @ m.cov_params().values @ a) + len(months) * m.scale
    q = stats.t.ppf(0.5 + level / 2, m.df_resid)
    return mean, mean - q * np.sqrt(var), mean + q * np.sqrt(var)


def fy(d):
    d = pd.DatetimeIndex(d)
    return np.where(d.month >= FY_START_MONTH, d.year + 1, d.year)


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    comp, rm, sp = f["company_month"], f["rep_month"], f["salesperson"]
    y = comp.set_index("month_start")["sales"].asfreq("MS")
    last_origin = y.index[-BACKTEST_MONTHS - 1]
    origins = [last_origin - pd.DateOffset(months=k) for k in range(3, -1, -1)]

    models = ["Seasonal naive", "Naive x growth", "Trend + quarter rhythm", "Holt-Winters"]
    rows, bt = [], []
    for m in models:
        per = []
        for o in origins:
            train = y[:o]
            test = y[o + pd.DateOffset(months=1):o + pd.DateOffset(months=BACKTEST_MONTHS)]
            p, _, _ = fit_predict(m, train, test.index)
            e = test.values - p
            per.append((np.abs(e).sum() / test.sum(), np.mean(np.abs(e) / test.values), p.sum() / test.sum() - 1))
            bt.append(pd.DataFrame({"origin": o, "month_start": test.index, "model": m, "actual": test.values,
                                    "forecast": p}))
        per = np.array(per)
        rows.append({"model": m, "wape": per[:, 0].mean(), "mape": per[:, 1].mean(), "bias_pct": per[:, 2].mean(),
                     "wape_latest_origin": per[-1, 0], "bias_latest_origin": per[-1, 2], "origins": len(origins)})
    sc = pd.DataFrame(rows).sort_values("wape").reset_index(drop=True)
    best = sc.iloc[0]["model"]
    sc["selected"] = sc["model"] == best
    print(sc.round(4).to_string(index=False))

    fut = pd.date_range(AS_OF + pd.Timedelta(days=1), HORIZON_END, freq="MS")
    mean, lo, hi = fit_predict(best, y, fut, sims=True)
    fc = pd.DataFrame({"month_start": fut, "forecast": mean, "low": lo, "high": hi})
    fc["fiscal_year"] = fy(fc["month_start"])

    # company target = Director of Sales' target (company-level number)
    dir_key = 277
    tgt = f["targets"]
    comp_t = tgt[tgt["EmployeeKey"] == dir_key].set_index("TargetMonth")["Target"]
    fc["company_target"] = fc["month_start"].map(comp_t)
    hist = pd.DataFrame({"month_start": y.index, "actual": y.values})
    hist["company_target"] = hist["month_start"].map(comp_t)
    hist["fiscal_year"] = fy(hist["month_start"])

    land = []
    for year in [2020, 2021]:
        a = hist.loc[hist["fiscal_year"] == year, "actual"].sum()
        months = pd.DatetimeIndex(fc.loc[fc["fiscal_year"] == year, "month_start"])
        if best == "Trend + quarter rhythm":
            fsum, flo, fhi = total_interval(y, months)
        else:
            sel = fc["fiscal_year"] == year
            fsum, flo, fhi = fc.loc[sel, "forecast"].sum(), fc.loc[sel, "low"].sum(), fc.loc[sel, "high"].sum()
        t_ = comp_t[fy(comp_t.index) == year].sum()
        land.append({"fiscal_year": year, "actual_to_date": a, "forecast_rest": fsum, "landing": a + fsum,
                     "low": a + flo, "high": a + fhi, "company_target": t_,
                     "projected_attainment": (a + fsum) / t_, "attainment_low": (a + flo) / t_,
                     "attainment_high": (a + fhi) / t_})
    land = pd.DataFrame(land)
    print(land.round(3).to_string(index=False))

    # split by rep: share of the last 12 months of sales
    last12 = rm[(rm["month_start"] > AS_OF - pd.DateOffset(months=12)) & (rm["has_actuals"] == 1)]
    share = last12.groupby("EmployeeKey")["actual"].sum()
    share = share / share.sum()
    rep_fc = pd.concat([pd.DataFrame({"EmployeeKey": k, "month_start": fut, "forecast": mean * w})
                        for k, w in share.items()], ignore_index=True)
    rep_fc["fiscal_year"] = fy(rep_fc["month_start"])
    rt = tgt[tgt["EmployeeKey"] != dir_key].groupby(["EmployeeKey", "fiscal_year"])["Target"].sum()
    proj = (rep_fc[rep_fc["fiscal_year"] == 2021].groupby("EmployeeKey")["forecast"].sum().rename("fy2021_forecast")
            .to_frame().join(rt.xs(2021, level="fiscal_year").rename("fy2021_target"), how="outer"))
    proj["fy2021_share_of_sales"] = share.reindex(proj.index)
    proj["projected_attainment"] = proj["fy2021_forecast"] / proj["fy2021_target"]
    proj = proj.join(sp.set_index("EmployeeKey")["Salesperson"]).reset_index()
    print(proj.round(2).to_string(index=False))

    sc.round(4).to_csv(PROCESSED / "forecast_scores.csv", index=False)
    pd.concat(bt).round(2).to_csv(PROCESSED / "forecast_backtest.csv", index=False)
    fc.round(2).to_csv(PROCESSED / "fact_sales_forecast.csv", index=False)
    rep_fc.round(2).to_csv(PROCESSED / "fact_rep_forecast.csv", index=False)
    land.round(4).to_csv(PROCESSED / "fy_landing.csv", index=False)
    proj.round(4).to_csv(PROCESSED / "rep_fy2021_projection.csv", index=False)
    print(f"selected {best}; Jun 2020 - Jun 2021 forecast {mean.sum():,.0f}")


if __name__ == "__main__":
    main()
