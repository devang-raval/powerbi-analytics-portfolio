"""PM2.5 forecast 1, 3 and 7 days ahead, plus a health alert above 90 ug/m3.

Train Jan 2018 - Jun 2019, test Jul 2019 - 24 Mar 2020. The test stops before lockdown.
Compared with "same as today", the seasonal median, ridge and gradient boosting.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

from config import ALERT_PM25, BASE_YEARS, INTERIM, MIN_COVERAGE, PROCESSED, RANDOM_STATE, TEST_END, TRAIN_END

HORIZONS = [1, 3, 7]
LOGS = ["pm_today", "pm_7d", "pm_30d", "clim_target", "clim_today", "no2_today", "pm10_today"]
MODELS = ["Persistence", "Climatology", "Ridge (log)", "Gradient boosting"]


def eligible(d):
    pm = d.set_index("Date").groupby("City")["PM2.5"]
    windows = [("2018-01-01", "2018-12-31"), ("2019-01-01", "2019-12-31"), ("2020-01-01", "2020-03-24")]
    return [c for c, s in pm if all(s.loc[a:b].notna().mean() >= MIN_COVERAGE for a, b in windows)]


def frame(d, cities, h):
    rows = []
    for c in cities:
        s = d[d["City"] == c].set_index("Date").asfreq("D")
        f = pd.DataFrame(index=s.index)
        f["City"] = c
        f["target"] = s["PM2.5"].shift(-h)
        f["pm_today"] = s["PM2.5"]
        f["pm_7d"] = s["PM2.5"].rolling(7, min_periods=4).mean()
        f["pm_30d"] = s["PM2.5"].rolling(30, min_periods=15).mean()
        f["no2_today"] = s["NO2"]
        f["pm10_today"] = s["PM10"]
        f["month_today"] = f.index.month
        f["month_target"] = (f.index + pd.Timedelta(days=h)).month
        f["diwali_target"] = s["diwali_offset"].shift(-h).between(-1, 2).astype(int)
        rows.append(f.reset_index().rename(columns={"Date": "origin"}))
    f = pd.concat(rows, ignore_index=True)
    f = f[f["origin"] >= "2018-01-01"].copy()
    f["date"] = f["origin"] + pd.Timedelta(days=h)
    f["horizon"] = h
    train = f[f["origin"] <= TRAIN_END - pd.Timedelta(days=h)].dropna(subset=["target"])
    clim = train.groupby(["City", "month_target"])["target"].median()
    f["clim_target"] = f.set_index(["City", "month_target"]).index.map(clim).values
    f["clim_today"] = f.set_index(["City", "month_today"]).index.map(clim.rename_axis(["City", "month_today"])).values
    return f


def ridge_X(t, fill):
    x = t[LOGS].copy()
    for c in LOGS:
        x[c] = np.log1p(x[c].fillna(fill[c]))
    x["diwali_target"] = t["diwali_target"]
    return x


def main():
    d = pd.read_pickle(INTERIM / "daily.pkl")
    cities = eligible(d)
    codes = {c: i for i, c in enumerate(sorted(cities))}
    all_rows, scores, by_city = [], [], []
    for h in HORIZONS:
        f = frame(d, cities, h).dropna(subset=["pm_today", "clim_target", "clim_today"])
        f["city_code"] = f["City"].map(codes)
        f["period"] = np.where(f["origin"] <= TRAIN_END - pd.Timedelta(days=h), "Train",
                               np.where(f["date"] <= TEST_END, "Test", "Lockdown & after"))
        f.loc[(f["period"] == "Test") & (f["origin"] <= TRAIN_END), "period"] = "Gap"   # target overlaps train end
        tr = f[f["period"] == "Train"].dropna(subset=["target"])
        fill = tr[LOGS].median()
        ridge = Ridge(alpha=1.0).fit(ridge_X(tr, fill), np.log1p(tr["target"]))
        gcols = LOGS + ["diwali_target", "city_code"]
        gb = HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, learning_rate=0.05,
                                           max_leaf_nodes=31, min_samples_leaf=30,
                                           categorical_features=[len(gcols) - 1],
                                           random_state=RANDOM_STATE).fit(tr[gcols], tr["target"])
        f["Persistence"] = f["pm_today"]
        f["Climatology"] = f["clim_target"]
        f["Ridge (log)"] = np.expm1(ridge.predict(ridge_X(f, fill)))
        f["Gradient boosting"] = gb.predict(f[gcols])

        ev = f[f["period"] == "Test"].dropna(subset=["target"])
        lk = f[f["period"] == "Lockdown & after"].dropna(subset=["target"])
        for m in MODELS:
            y, p = ev["target"], ev[m]
            a, b = y > ALERT_PM25, p > ALERT_PM25
            scores.append({"horizon_days": h, "model": m, "mae": mean_absolute_error(y, p),
                           "bias": float((p - y).mean()),
                           "alert_precision": float((a & b).sum() / max(b.sum(), 1)),
                           "alert_recall": float((a & b).sum() / max(a.sum(), 1)),
                           "alert_days_actual": int(a.sum()), "test_rows": len(ev),
                           "mae_lockdown": mean_absolute_error(lk["target"], lk[m]) if len(lk) else np.nan})
        all_rows.append(f)

    sc = pd.DataFrame(scores)
    sc["skill_vs_persistence"] = 1 - sc["mae"] / sc.groupby("horizon_days")["mae"].transform(
        lambda s: s[sc.loc[s.index, "model"] == "Persistence"].iloc[0])
    best = (sc[sc["model"] != "Persistence"].groupby("model")["skill_vs_persistence"].mean().idxmax())
    sc["selected"] = sc["model"] == best
    print(sc.round(3).to_string(index=False))

    fc = pd.concat(all_rows, ignore_index=True)
    fc["forecast"] = fc[best]
    for h in HORIZONS:
        ev = fc[(fc["period"] == "Test") & (fc["horizon"] == h)].dropna(subset=["target"])
        for c, t in ev.groupby("City"):
            by_city.append({"City": c, "horizon_days": h, "test_days": len(t), "mean_pm25": t["target"].mean(),
                            "mae_persistence": mean_absolute_error(t["target"], t["Persistence"]),
                            "mae_model": mean_absolute_error(t["target"], t["forecast"]),
                            "alert_days": int((t["target"] > ALERT_PM25).sum()),
                            "alerts_caught": int(((t["target"] > ALERT_PM25) & (t["forecast"] > ALERT_PM25)).sum()),
                            "false_alerts": int(((t["target"] <= ALERT_PM25) & (t["forecast"] > ALERT_PM25)).sum())})
    bc = pd.DataFrame(by_city)
    bc["skill_vs_persistence"] = 1 - bc["mae_model"] / bc["mae_persistence"]

    out = fc[["City", "origin", "date", "horizon", "period", "target"] + MODELS + ["forecast"]].rename(
        columns={"target": "actual", "horizon": "horizon_days"})
    out = out[out["period"] != "Gap"]
    out["alert_forecast"] = (out["forecast"] > ALERT_PM25).astype(int)
    out["alert_actual"] = np.where(out["actual"].notna(), (out["actual"] > ALERT_PM25).astype(float), np.nan)
    for m in MODELS + ["forecast"]:
        out[m] = out[m].round(1)

    # Jul-Dec 2020 outlook: what a normal year looked like (2018 and 2019, same month)
    base = d[d["year"].isin(BASE_YEARS) & d["City"].isin(cities)]
    mon = base.groupby(["City", "year", "month"])["PM2.5"].median().unstack("year")
    ol = pd.DataFrame({"normal_pm25": mon.mean(axis=1), "low": mon.min(axis=1), "high": mon.max(axis=1)}).reset_index()
    ol = ol[ol["month"] >= 7].copy()
    share = base.assign(over=base["PM2.5"] > ALERT_PM25).groupby(["City", "month"])["over"].mean()
    ol["share_days_over_90"] = ol.set_index(["City", "month"]).index.map(share).values
    ol[["normal_pm25", "low", "high", "share_days_over_90"]] = ol[["normal_pm25", "low", "high",
                                                                   "share_days_over_90"]].round(3)
    ol["month_start"] = pd.to_datetime(dict(year=2020, month=ol["month"], day=1))

    sc.round(4).to_csv(PROCESSED / "forecast_scores.csv", index=False)
    bc.round(4).to_csv(PROCESSED / "forecast_scores_by_city.csv", index=False)
    out.to_csv(PROCESSED / "fact_forecast.csv", index=False)
    ol.to_csv(PROCESSED / "fact_outlook_2020h2.csv", index=False)
    pd.Series(cities, name="City").to_csv(INTERIM / "forecast_cities.csv", index=False)
    print(f"cities modelled: {len(cities)}; selected {best}; rows {len(out):,}")


if __name__ == "__main__":
    main()
