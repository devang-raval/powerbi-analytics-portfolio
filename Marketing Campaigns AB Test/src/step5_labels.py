"""Lead score for the bank's call list.

Trained on May 2008 - May 2009 and tested on Jun 2009 - Nov 2010, after the bank changed its approach.
Call length is left out: it is only known once the call is over.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from config import INTERIM, MACRO, PROCESSED, RANDOM_STATE, RISK_TIERS, TRAIN_END

CAT = ["job", "marital", "education", "default", "housing", "loan", "contact", "day_of_week", "prev_outcome",
       "age_band"]
NUM = ["age", "calls_this_campaign", "previous", "contacted_before"]
SETS = {"Customer only": NUM, "Customer + economy": NUM + MACRO}


def make(kind, num):
    if kind == "Logistic regression":
        pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore"), CAT), ("n", StandardScaler(), num)])
        return Pipeline([("p", pre), ("m", LogisticRegression(C=0.5, max_iter=3000))])
    pre = ColumnTransformer([("c", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CAT),
                             ("n", "passthrough", num)])
    return Pipeline([("p", pre), ("m", HistGradientBoostingClassifier(
        categorical_features=list(range(len(CAT))), learning_rate=0.05, max_iter=300, max_leaf_nodes=31,
        min_samples_leaf=50, l2_regularization=1.0, random_state=RANDOM_STATE))])


def top_decile(y, p):
    return y[p >= np.quantile(p, 0.9)].mean()


def gains(y, p, name):
    o = np.argsort(-p)
    caught = np.cumsum(y[o]) / y.sum()
    share = np.arange(1, len(y) + 1) / len(y)
    idx = np.unique(np.linspace(0, len(y) - 1, 200).astype(int))
    return pd.DataFrame({"model": name, "share_called": share[idx], "share_of_subscribers": caught[idx]})


def main():
    b = pd.read_pickle(INTERIM / "bank_features.pkl")
    tr, te = b[b["year_month"] <= TRAIN_END], b[b["year_month"] > TRAIN_END]
    ytr, yte = tr["subscribed"].to_numpy(), te["subscribed"].to_numpy()

    rows, curves, preds = [], [], {}
    for fs, num in SETS.items():
        for kind in ["Logistic regression", "Gradient boosting"]:
            m = make(kind, num).fit(tr[CAT + num], ytr)
            p = m.predict_proba(te[CAT + num])[:, 1]
            name = f"{kind} ({fs.lower()})"
            preds[name] = p
            rows.append({"model": name, "features": fs, "algorithm": kind, "auc": roc_auc_score(yte, p),
                         "avg_precision": average_precision_score(yte, p), "brier": brier_score_loss(yte, p),
                         "top_decile_rate": top_decile(yte, p), "mean_predicted": p.mean(), "actual_rate": yte.mean(),
                         "train_rows": len(tr), "test_rows": len(te)})
            curves.append(gains(yte, p, name))
    sc = pd.DataFrame(rows)
    sc["top_decile_lift"] = sc["top_decile_rate"] / yte.mean()
    best = sc.sort_values("auc", ascending=False).iloc[0]
    sc["selected"] = sc["model"] == best["model"]
    print(sc.round(3).to_string(index=False))

    # every call's score out of fold (all periods), with the selected spec
    num = SETS[best["features"]]
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    b["lead_score"] = cross_val_predict(make(best["algorithm"], num), b[CAT + num], b["subscribed"], cv=cv,
                                        method="predict_proba")[:, 1].round(4)
    b["lead_tier"] = np.select([b["lead_score"] >= RISK_TIERS[0][0], b["lead_score"] >= RISK_TIERS[1][0]],
                               ["Hot", "Warm"], "Cold")
    b["oot_score"] = np.nan
    b.loc[te.index, "oot_score"] = preds[best["model"]].round(4)
    tiers = (b.groupby("lead_tier").agg(calls=("call_id", "size"), subscribed=("subscribed", "sum"),
                                        rate=("subscribed", "mean"), avg_score=("lead_score", "mean"))
             .reindex(["Hot", "Warm", "Cold"]).reset_index())
    tiers["share_of_subscribers"] = tiers["subscribed"] / tiers["subscribed"].sum()
    tiers["share_of_calls"] = tiers["calls"] / tiers["calls"].sum()

    # random 5-fold CV for comparison (it mixes periods, so it looks better)
    sc["auc_random_cv_all_periods"] = np.where(sc["selected"], roc_auc_score(b["subscribed"], b["lead_score"]), np.nan)

    # expected vs actual by month, before and after re-levelling on the first three months
    t = b.loc[te.index].copy()
    first3 = sorted(t["year_month"].unique())[:3]
    cal = t["year_month"].isin(first3)
    logit = np.log(t["oot_score"] / (1 - t["oot_score"]))
    lo, hi = -10.0, 10.0
    for _ in range(60):                                   # shift so the calibration months match exactly
        mid = (lo + hi) / 2
        if (1 / (1 + np.exp(-(logit[cal] + mid)))).mean() < t.loc[cal, "subscribed"].mean():
            lo = mid
        else:
            hi = mid
    shift = (lo + hi) / 2
    t["recal_score"] = 1 / (1 + np.exp(-(logit + shift)))
    mon = (t.groupby("year_month").agg(calls=("call_id", "size"), actual=("subscribed", "sum"),
                                       expected_raw=("oot_score", "sum"), expected_recalibrated=("recal_score", "sum"))
           .reset_index())
    mon["used_for_recalibration"] = mon["year_month"].isin(first3).astype(int)
    mon["error_raw"] = mon["expected_raw"] / mon["actual"] - 1
    mon["error_recalibrated"] = mon["expected_recalibrated"] / mon["actual"] - 1
    after = mon[mon["used_for_recalibration"] == 0]
    sc["recal_logit_shift"] = np.where(sc["selected"], shift, np.nan)
    sc["recal_total_error_after"] = np.where(sc["selected"], after["expected_recalibrated"].sum() / after["actual"].sum() - 1,
                                             np.nan)
    sc["raw_total_error_after"] = np.where(sc["selected"], after["expected_raw"].sum() / after["actual"].sum() - 1, np.nan)
    sc["recal_monthly_mape_after"] = np.where(sc["selected"], after["error_recalibrated"].abs().mean(), np.nan)

    # drivers: odds ratios from a plain logit on the customer-only features (whole file)
    X = pd.get_dummies(b[["contact", "prev_outcome", "default", "age_band"]], drop_first=False).astype(float)
    X = X.drop(columns=["contact_telephone", "prev_outcome_Never contacted", "default_no", "age_band_35-44"])
    X["calls_this_campaign"] = b["calls_this_campaign"]
    X["student_or_retired"] = b["is_student_or_retired"]
    X["has_any_loan"] = b["has_any_loan"]
    X["euribor_pct"] = b["euribor3m"]
    lg = sm.Logit(b["subscribed"], sm.add_constant(X)).fit(disp=0)
    ci = lg.conf_int()
    orr = pd.DataFrame({"feature": X.columns, "odds_ratio": np.exp(lg.params[X.columns]),
                        "ci_low": np.exp(ci.loc[X.columns, 0]), "ci_high": np.exp(ci.loc[X.columns, 1]),
                        "p_value": lg.pvalues[X.columns]}).sort_values("odds_ratio")

    sc.round(4).to_csv(PROCESSED / "lead_model_scores.csv", index=False)
    pd.concat(curves).round(4).to_csv(PROCESSED / "lead_gains_curve.csv", index=False)
    tiers.round(4).to_csv(PROCESSED / "lead_tier_validation.csv", index=False)
    mon.round(4).to_csv(PROCESSED / "fact_bank_forecast_check.csv", index=False)
    orr.round(4).to_csv(PROCESSED / "subscription_odds_ratios.csv", index=False)
    b.to_pickle(INTERIM / "bank_labelled.pkl")
    print(tiers.round(3).to_string(index=False))
    print(mon.round(2).to_string(index=False))
    print(orr.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
