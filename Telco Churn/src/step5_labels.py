"""Churn score, risk and value tiers, the action list and the contract-offer scenario.

Scores are out-of-fold. The offer scenario re-scores high-risk monthly customers on a one-year contract.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from config import HIGH_VALUE_SHARE, INTERIM, PROCESSED, RANDOM_STATE, RISK_TIERS, TEST_SIZE

CAT = ["Contract", "InternetService", "PaymentMethod", "tenure_band", "gender", "SeniorCitizen", "Partner",
       "Dependents", "PaperlessBilling", "PhoneService"]
NUM = ["tenure", "MonthlyCharges", "n_addons", "n_streaming", "MultipleLines_flag", "OnlineSecurity_flag",
       "OnlineBackup_flag", "DeviceProtection_flag", "TechSupport_flag", "price_change_pct", "charge_per_service"]


def models():
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", drop="first"), CAT),
                             ("num", StandardScaler(), NUM)])
    return {"Logistic regression": Pipeline([("pre", pre), ("m", LogisticRegression(max_iter=2000, C=0.5))]),
            "Gradient boosting": Pipeline([("pre", ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT),
                                                                      ("num", "passthrough", NUM)])),
                                           ("m", HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05,
                                                                                max_leaf_nodes=15, min_samples_leaf=40,
                                                                                random_state=RANDOM_STATE))])}


def evaluate(d):
    X, y = d[CAT + NUM], d["churned"]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)
    rows, gains = [], []
    for name, m in models().items():
        p = m.fit(Xtr, ytr).predict_proba(Xte)[:, 1]
        order = np.argsort(-p)
        top = yte.to_numpy()[order][: len(p) // 10]
        rows.append({"model": name, "auc": roc_auc_score(yte, p), "avg_precision": average_precision_score(yte, p),
                     "brier": brier_score_loss(yte, p), "top_decile_churn_rate": top.mean(),
                     "top_decile_lift": top.mean() / yte.mean(), "test_customers": len(yte)})
        cum = np.cumsum(yte.to_numpy()[order]) / yte.sum()
        gains += [{"model": name, "share_contacted": (i + 1) / len(p), "share_of_churners_caught": cum[i]}
                  for i in range(0, len(p), 10)]
    return pd.DataFrame(rows), pd.DataFrame(gains)


def odds_ratios(d):
    """Adjusted effects with confidence intervals - the explainable story behind the score."""
    X = pd.get_dummies(d[["Contract", "InternetService", "PaymentMethod", "PaperlessBilling", "SeniorCitizen",
                          "Dependents"]], drop_first=True).astype(float)
    X["tenure_years"] = d["tenure"] / 12
    X["monthly_charges_per_10"] = d["MonthlyCharges"] / 10
    for c in ["OnlineSecurity_flag", "TechSupport_flag", "OnlineBackup_flag", "DeviceProtection_flag", "n_streaming"]:
        X[c] = d[c]
    res = sm.Logit(d["churned"], sm.add_constant(X)).fit(disp=False)
    ci = res.conf_int()
    out = pd.DataFrame({"feature": res.params.index, "odds_ratio": np.exp(res.params),
                        "ci_low": np.exp(ci[0]), "ci_high": np.exp(ci[1]), "p_value": res.pvalues}).iloc[1:]
    return out.sort_values("odds_ratio")


def main():
    d = pd.read_csv(INTERIM / "feat_customers.csv")
    proj = pd.read_csv(INTERIM / "customer_projection.csv")
    scores, gains = evaluate(d)
    print(scores.round(4).to_string(index=False))
    best = scores.sort_values("auc", ascending=False).iloc[0]["model"]

    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    d["churn_score"] = cross_val_predict(models()[best], d[CAT + NUM], d["churned"], cv=cv, method="predict_proba")[:, 1]
    d["risk_tier"] = np.select([d["churn_score"] >= RISK_TIERS[0][0], d["churn_score"] >= RISK_TIERS[1][0]],
                               ["High", "Medium"], "Low")
    tier_val = (d.groupby("risk_tier").agg(customers=("customerID", "size"), churned=("churned", "sum"),
                                           churn_rate=("churned", "mean"), avg_score=("churn_score", "mean"))
                .reindex(["High", "Medium", "Low"]).reset_index())
    tier_val["share_of_churners"] = tier_val["churned"] / tier_val["churned"].sum()

    d = d.merge(proj, on="customerID", how="left")
    act = d["churned"] == 0
    cut = d.loc[act, "exp_revenue_12m"].quantile(1 - HIGH_VALUE_SHARE)
    d["value_tier"] = np.where(~act, "Churned", np.where(d["exp_revenue_12m"] >= cut, "High value", "Standard"))
    hi_risk = d["risk_tier"] == "High"
    d["action"] = np.select([~act, hi_risk & (d["value_tier"] == "High value"), hi_risk,
                             d["value_tier"] == "High value"],
                            ["Already churned", "Save now", "Nurture cheaply", "Protect"], "Maintain")

    # offer scenario: high-risk monthly customers on a one-year contract
    final = models()[best].fit(d[CAT + NUM], d["churned"])
    target = act & hi_risk & (d["Contract"] == "Month-to-month")
    alt = d.loc[target, CAT + NUM].copy()
    alt["Contract"] = "One year"
    d["score_if_one_year"] = np.nan
    d.loc[target, "score_if_one_year"] = final.predict_proba(alt)[:, 1]
    base_p = final.predict_proba(d.loc[target, CAT + NUM])[:, 1]
    # both scores from the same full-data model (churn_score is out-of-fold)
    d["scenario_score_drop"] = np.nan
    d.loc[target, "scenario_score_drop"] = base_p - d.loc[target, "score_if_one_year"]
    scen = pd.DataFrame([{"customers_targeted": int(target.sum()), "mrr_targeted": d.loc[target, "MonthlyCharges"].sum(),
                          "avg_score_now": base_p.mean(), "avg_score_one_year": d.loc[target, "score_if_one_year"].mean(),
                          "expected_churners_now": base_p.sum(),
                          "expected_churners_one_year": d.loc[target, "score_if_one_year"].sum()}])
    scen["churners_avoided_if_all_accept"] = scen["expected_churners_now"] - scen["expected_churners_one_year"]
    scen["mrr_protected_if_all_accept"] = (d.loc[target, "MonthlyCharges"] * (base_p - d.loc[target, "score_if_one_year"])).sum()
    print(tier_val.round(3).to_string(index=False))
    print(scen.round(1).T.to_string())
    print(d.loc[act, "action"].value_counts().to_string())

    odds_ratios(d).to_csv(PROCESSED / "churn_odds_ratios.csv", index=False)
    scores.assign(selected=scores["model"] == best).to_csv(PROCESSED / "churn_model_scores.csv", index=False)
    gains.to_csv(PROCESSED / "churn_gains_curve.csv", index=False)
    tier_val.to_csv(PROCESSED / "risk_tier_validation.csv", index=False)
    scen.to_csv(PROCESSED / "retention_scenario.csv", index=False)
    d.to_csv(INTERIM / "labelled_customers.csv", index=False)


if __name__ == "__main__":
    main()
