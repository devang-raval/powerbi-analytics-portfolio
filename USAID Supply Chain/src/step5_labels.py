"""Late risk at booking, freight cost tier, and vendor and country scorecards.

The model is trained on shipments scheduled before 2014. Countries are compared with what their own
route and mode mix would predict.
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from config import (FREIGHT_TIERS, INTERIM, MIN_COUNTRY_SHIPMENTS, MIN_LEVEL, MIN_VENDOR_SHIPMENTS, OOT_SPLIT,
                    PROCESSED, RANDOM_STATE, RISK_TIERS)

CAT = ["fulfill_via", "mode", "inco_term", "country", "vendor", "main_product_group", "main_sub_class",
       "quote_sent_status", "sched_month"]
NUM = ["log_value", "log_packs", "lines", "items", "first_line_share", "quote_to_schedule_days"]


def models():
    lr_pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=MIN_LEVEL), CAT),
        ("num", Pipeline([("i", SimpleImputer(strategy="median", add_indicator=True)), ("s", StandardScaler())]), NUM)])
    gb_pre = ColumnTransformer([
        ("cat", OrdinalEncoder(min_frequency=MIN_LEVEL, handle_unknown="use_encoded_value", unknown_value=-1,
                               encoded_missing_value=-1), CAT),
        ("num", "passthrough", NUM)])
    return {
        "Logistic regression": Pipeline([("pre", lr_pre), ("m", LogisticRegression(C=0.3, max_iter=4000))]),
        "Gradient boosting": Pipeline([("pre", gb_pre), ("m", HistGradientBoostingClassifier(
            categorical_features=list(range(len(CAT))), learning_rate=0.04, max_iter=300, max_leaf_nodes=15,
            min_samples_leaf=40, l2_regularization=1.0, random_state=RANDOM_STATE))]),
    }


def prep(df):
    X = df[CAT + NUM].copy()
    X[CAT] = X[CAT].fillna("Missing").astype(str)
    return X


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return c - h, c + h


def metrics(name, y, p, subset):
    top = np.zeros(len(p), bool)
    top[np.argsort(-p, kind="stable")[:int(round(0.1 * len(p)))]] = True   # exactly 10%, ties broken by order
    return {"model": name, "test_set": subset, "shipments": len(y), "late_rate": y.mean(),
            "auc": roc_auc_score(y, p), "avg_precision": average_precision_score(y, p), "brier": brier_score_loss(y, p),
            "top_decile_late_rate": y[top].mean(), "top_decile_share_of_late": y[top].sum() / y.sum(),
            "mean_predicted": p.mean()}


def gains(y, p, name):
    o = np.argsort(-p)
    caught = np.cumsum(y[o]) / y.sum()
    share = np.arange(1, len(y) + 1) / len(y)
    idx = np.unique(np.linspace(0, len(y) - 1, 200).astype(int))
    return pd.DataFrame({"model": name, "share_reviewed": share[idx], "share_of_late_caught": caught[idx]})


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    sh, li = f["shipments"].copy(), f["lines"]
    sh["log_value"] = np.log1p(sh["shipment_value"])
    sh["log_packs"] = np.log1p(sh["packs"])
    sh["sched_month"] = sh["scheduled"].dt.month
    model_set = sh[sh["schedule_suspect"] == 0].reset_index(drop=True)   # stale schedules (DQ-19) aren't a real target
    tr, te = model_set[model_set["scheduled"] < OOT_SPLIT], model_set[model_set["scheduled"] >= OOT_SPLIT]
    ytr, yte = tr["late"].values, te["late"].values
    rdc = (te["fulfill_via"] == "From RDC").values

    rows, curves, fitted = [], [], {}
    base = tr.groupby(["fulfill_via", "mode"])["late"].mean()
    p_base = pd.Series(list(zip(te["fulfill_via"], te["mode"]))).map(base).fillna(ytr.mean()).values
    preds = {"Route x mode rate (baseline)": p_base}
    for name, m in models().items():
        m.fit(prep(tr), ytr)
        preds[name] = m.predict_proba(prep(te))[:, 1]
        fitted[name] = m
    for name, p in preds.items():
        rows.append(metrics(name, yte, p, "All shipments 2014-15"))
        rows.append(metrics(name, yte[rdc], p[rdc], "Warehouse (RDC) shipments 2014-15"))
        curves.append(gains(yte, p, name))
    scores = pd.DataFrame(rows)
    scores["train_shipments"] = len(tr)
    allset = scores[scores["test_set"].str.startswith("All")]
    best = allset[~allset["model"].str.contains("baseline")].sort_values("auc", ascending=False).iloc[0]["model"]
    scores["selected"] = scores["model"] == best
    pd.set_option("display.width", 220)
    print(scores.round(3).to_string(index=False))

    pi = permutation_importance(fitted[best], prep(te), yte, scoring="roc_auc", n_repeats=5,
                                random_state=RANDOM_STATE)
    imp = (pd.DataFrame({"feature": CAT + NUM, "auc_drop": pi.importances_mean, "auc_drop_sd": pi.importances_std})
           .sort_values("auc_drop", ascending=False))
    print(imp.round(4).to_string(index=False))

    # out-of-fold scores for every modelled shipment; the final model scores the suspect-schedule ones
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    model_set["late_risk_score"] = cross_val_predict(models()[best], prep(model_set), model_set["late"], cv=cv,
                                                     method="predict_proba")[:, 1]
    final = models()[best].fit(prep(model_set), model_set["late"])
    sh = sh.merge(model_set[["shipment_id", "late_risk_score"]], on="shipment_id", how="left")
    miss = sh["late_risk_score"].isna()
    sh.loc[miss, "late_risk_score"] = final.predict_proba(prep(sh[miss]))[:, 1]
    sh["score_source"] = np.where(miss, "Final model (suspect schedule, not trained on)", "Out-of-fold")
    sh["risk_tier"] = np.select([sh["late_risk_score"] >= RISK_TIERS[0][0], sh["late_risk_score"] >= RISK_TIERS[1][0]],
                                ["High", "Medium"], "Low")
    v = sh[sh["score_source"] == "Out-of-fold"]
    tier_val = (v.groupby("risk_tier").agg(shipments=("shipment_id", "size"), late=("late", "sum"),
                                           late_rate=("late", "mean"), avg_score=("late_risk_score", "mean"),
                                           avg_delay_when_late=("delay_days", lambda d: d[d > 0].mean()))
                .reindex(["High", "Medium", "Low"]).reset_index())
    tier_val["share_of_shipments"] = tier_val["shipments"] / tier_val["shipments"].sum()
    tier_val["share_of_late"] = tier_val["late"] / tier_val["late"].sum()
    print(tier_val.round(3).to_string(index=False))

    # freight cost tier
    fp = sh["freight_pct_value"]
    sh["freight_tier"] = np.select([fp.isna(), fp < FREIGHT_TIERS[0][0], fp < FREIGHT_TIERS[1][0]],
                                   [np.where(sh["freight_status"] == "Recorded", "No value to compare",
                                             "Freight not in file"), FREIGHT_TIERS[0][1], FREIGHT_TIERS[1][1]],
                                   "Expensive (over 20%)")

    # vendor scorecard (direct drop only: the warehouse lines all say 'SCMS from RDC')
    dd = sh[(sh["fulfill_via"] == "Direct Drop") & (sh["schedule_suspect"] == 0)]
    avg = dd["late"].mean()
    vs = dd.groupby("vendor").agg(shipments=("shipment_id", "size"), late=("late", "sum"),
                                  value=("shipment_value", "sum"), on_exact_day=("on_exact_day", "mean"),
                                  median_delay_when_late=("delay_days", lambda d: d[d > 0].median()))
    vs = vs[vs["shipments"] >= MIN_VENDOR_SHIPMENTS].copy()
    vs["late_rate"] = vs["late"] / vs["shipments"]
    vs["ci_low"], vs["ci_high"] = wilson(vs["late"], vs["shipments"])
    vs["direct_drop_avg"] = avg
    vs["scorecard"] = np.where(vs["ci_high"] < avg, "Better than average",
                               np.where(vs["ci_low"] > avg, "Worse than average", "In line"))
    vs = vs.sort_values("shipments", ascending=False).reset_index()
    print(vs[["vendor", "shipments", "late_rate", "ci_low", "ci_high", "on_exact_day", "scorecard"]]
          .round(3).to_string(index=False))

    # country scorecard: observed vs the rate its route x mode mix predicts
    cs_base = sh[sh["schedule_suspect"] == 0].copy()
    mix = cs_base.groupby(["fulfill_via", "mode"])["late"].mean()
    cs_base["mix_expected"] = pd.Series(list(zip(cs_base["fulfill_via"], cs_base["mode"])),
                                        index=cs_base.index).map(mix)
    cs = cs_base.groupby("country").agg(region=("region", "first"), shipments=("shipment_id", "size"),
                                        late=("late", "sum"), expected_late=("mix_expected", "sum"),
                                        value=("shipment_value", "sum"),
                                        share_from_rdc=("fulfill_via", lambda s: (s == "From RDC").mean()),
                                        median_delay_when_late=("delay_days", lambda d: d[d > 0].median()))
    cs["late_rate"] = cs["late"] / cs["shipments"]
    cs["expected_rate"] = cs["expected_late"] / cs["shipments"]
    cs["ci_low"], cs["ci_high"] = wilson(cs["late"], cs["shipments"])
    big = cs["shipments"] >= MIN_COUNTRY_SHIPMENTS
    cs["scorecard"] = np.where(~big, "Too few shipments",
                               np.where(cs["ci_low"] > cs["expected_rate"], "Later than its mix predicts",
                                        np.where(cs["ci_high"] < cs["expected_rate"], "Better than its mix predicts",
                                                 "In line with its mix")))
    cs = cs.sort_values("shipments", ascending=False).reset_index()
    print(cs[cs["shipments"] >= MIN_COUNTRY_SHIPMENTS][["country", "shipments", "late_rate", "expected_rate", "ci_low", "ci_high", "scorecard"]]
          .round(3).to_string(index=False))

    scores.to_csv(PROCESSED / "late_model_scores.csv", index=False)
    pd.concat(curves).to_csv(PROCESSED / "late_gains_curve.csv", index=False)
    imp.to_csv(PROCESSED / "late_feature_importance.csv", index=False)
    tier_val.to_csv(PROCESSED / "risk_tier_validation.csv", index=False)
    vs.to_csv(PROCESSED / "vendor_scorecard.csv", index=False)
    cs.to_csv(PROCESSED / "country_scorecard.csv", index=False)
    pd.to_pickle({"lines": li, "shipments": sh, "monthly": f["monthly"], "vendors": vs, "countries": cs},
                 INTERIM / "labelled.pkl")


if __name__ == "__main__":
    main()
