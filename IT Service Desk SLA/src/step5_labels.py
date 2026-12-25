"""SLA breach score, ping-pong and frequent-caller flags, and the resolver group scorecard.

The score is trained on tickets opened before 9 May and tested on later ones.
Group 70 is the front desk (53% of tickets land there first and it keeps the easy ones), so it is left out
of the resolver average.
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, OrdinalEncoder, StandardScaler

from config import (FREQUENT_CALLER, INTERIM, MIN_GROUP_TICKETS, MIN_LEVEL, OOT_SPLIT, PING_PONG, PROCESSED,
                    RANDOM_STATE, RISK_TIERS)

CAT = ["priority", "contact_type", "category", "subcategory", "u_symptom", "location", "first_group",
       "opened_dow", "day_type"]
NUM = ["opened_hour", "business_hours", "backlog_at_open", "group_backlog_at_open", "caller_prior_tickets",
       "caller_tickets_7d", "first_assignee_missing"]
LOGS = ["backlog_at_open", "group_backlog_at_open", "caller_prior_tickets", "caller_tickets_7d"]


def models():
    lr_pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=MIN_LEVEL), CAT),
        ("log", Pipeline([("l", FunctionTransformer(np.log1p)), ("s", StandardScaler())]), LOGS),
        ("num", StandardScaler(), [c for c in NUM if c not in LOGS])])
    gb_pre = ColumnTransformer([
        ("cat", OrdinalEncoder(min_frequency=MIN_LEVEL, handle_unknown="use_encoded_value", unknown_value=-1,
                               encoded_missing_value=-1), CAT),
        ("num", "passthrough", NUM)])
    return {
        "Logistic regression": Pipeline([("pre", lr_pre), ("m", LogisticRegression(C=0.5, max_iter=3000))]),
        "Gradient boosting": Pipeline([("pre", gb_pre), ("m", HistGradientBoostingClassifier(
            categorical_features=list(range(len(CAT))), learning_rate=0.05, max_iter=400, max_leaf_nodes=31,
            min_samples_leaf=40, l2_regularization=1.0, random_state=RANDOM_STATE))]),
    }


def top_decile(y, p):
    cut = np.quantile(p, 0.9)
    return y[p >= cut].mean()


def gains(y, p, name):
    o = np.argsort(-p)
    caught = np.cumsum(y[o]) / y.sum()
    share = np.arange(1, len(y) + 1) / len(y)
    idx = np.unique(np.linspace(0, len(y) - 1, 200).astype(int))
    return pd.DataFrame({"model": name, "share_reviewed": share[idx], "share_of_breaches_caught": caught[idx]})


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return c - h, c + h


def prep(df):
    X = df[CAT + NUM].copy()
    X[CAT] = X[CAT].fillna("Missing").astype(str)
    return X


def main():
    inc = pd.read_csv(INTERIM / "incident_features.csv", parse_dates=["opened_at"])
    st = inc[inc["period"] == "Steady state"].reset_index(drop=True)
    tr, te = st[st["opened_at"] < OOT_SPLIT], st[st["opened_at"] >= OOT_SPLIT]
    ytr, yte = tr["breached"].values, te["breached"].values

    rows, curves, fitted = [], [], {}
    base = tr.groupby("priority")["breached"].mean()
    p_base = te["priority"].map(base).fillna(ytr.mean()).values
    for name, p in [("Priority only (baseline)", p_base)]:
        rows.append({"model": name, "auc": roc_auc_score(yte, p), "avg_precision": average_precision_score(yte, p),
                     "brier": brier_score_loss(yte, p), "top_decile_breach_rate": top_decile(yte, p),
                     "mean_predicted": p.mean(), "actual_rate": yte.mean()})
        curves.append(gains(yte, p, name))
    for name, m in models().items():
        m.fit(prep(tr), ytr)
        p = m.predict_proba(prep(te))[:, 1]
        fitted[name] = m
        rows.append({"model": name, "auc": roc_auc_score(yte, p), "avg_precision": average_precision_score(yte, p),
                     "brier": brier_score_loss(yte, p), "top_decile_breach_rate": top_decile(yte, p),
                     "mean_predicted": p.mean(), "actual_rate": yte.mean()})
        curves.append(gains(yte, p, name))
    scores = pd.DataFrame(rows)
    scores["top_decile_lift"] = scores["top_decile_breach_rate"] / yte.mean()
    scores["train_tickets"], scores["test_tickets"] = len(tr), len(te)
    best = scores[~scores["model"].str.contains("baseline")].sort_values("auc", ascending=False).iloc[0]["model"]
    scores["selected"] = scores["model"] == best
    print(scores.round(4).to_string(index=False))

    # permutation importance on the test set
    pi = permutation_importance(fitted[best], prep(te), yte, scoring="roc_auc", n_repeats=5,
                                random_state=RANDOM_STATE)
    imp = (pd.DataFrame({"feature": CAT + NUM, "auc_drop": pi.importances_mean, "auc_drop_sd": pi.importances_std})
           .sort_values("auc_drop", ascending=False))

    # scores for every ticket: out-of-fold in steady state, final model elsewhere
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    st["breach_score"] = cross_val_predict(models()[best], prep(st), st["breached"], cv=cv,
                                           method="predict_proba")[:, 1]
    final = models()[best].fit(prep(st), st["breached"])
    inc = inc.merge(st[["number", "breach_score"]], on="number", how="left")
    other = inc["breach_score"].isna()
    inc.loc[other, "breach_score"] = final.predict_proba(prep(inc[other]))[:, 1]
    inc["score_source"] = np.where(other, "Final model (not in steady-state training)", "Out-of-fold")
    inc["risk_tier"] = np.select([inc["breach_score"] >= RISK_TIERS[0][0], inc["breach_score"] >= RISK_TIERS[1][0]],
                                 ["High", "Medium"], "Low")
    sv = inc[inc["period"] == "Steady state"]
    tier_val = (sv.groupby("risk_tier").agg(tickets=("number", "size"), breached=("breached", "sum"),
                                            breach_rate=("breached", "mean"), avg_score=("breach_score", "mean"))
                .reindex(["High", "Medium", "Low"]).reset_index())
    tier_val["share_of_breaches"] = tier_val["breached"] / tier_val["breached"].sum()
    print(tier_val.round(3).to_string(index=False))

    # rule labels
    inc["ping_pong"] = (inc["reassignment_count"] >= PING_PONG).astype(int)
    calls = inc[inc["in_window"] == 1].groupby("caller_id").size()
    inc["caller_tickets_window"] = inc["caller_id"].map(calls).fillna(0).astype(int)
    inc["frequent_caller"] = (inc["caller_tickets_window"] >= FREQUENT_CALLER).astype(int)

    # group scorecard (final group = the group that resolved it)
    l2 = sv[~sv["final_group"].isin(["Group 70", "Unassigned"])]
    desk = l2["made_sla"].mean()
    g = sv.groupby("final_group").agg(tickets=("number", "size"), met=("made_sla", "sum"),
                                      median_res_hours=("resolution_hours", "median"),
                                      ping_pong_rate=("reassignment_count", lambda s: (s >= PING_PONG).mean()),
                                      share_moderate=("priority", lambda s: (s == "3 - Moderate").mean()))
    g = g[(g["tickets"] >= MIN_GROUP_TICKETS) & (g.index != "Unassigned")].copy()
    g["sla_rate"] = g["met"] / g["tickets"]
    g["ci_low"], g["ci_high"] = wilson(g["met"], g["tickets"])
    g["scorecard"] = np.where(g.index == "Group 70", "Service desk (L1)",
                              np.where(g["ci_low"] > desk, "Above resolver average",
                                       np.where(g["ci_high"] < desk, "Below resolver average", "In line")))
    g["resolver_avg_sla"] = desk
    g = g.sort_values("tickets", ascending=False).reset_index()
    print(g[["final_group", "tickets", "sla_rate", "ci_low", "ci_high", "scorecard"]].round(3).head(15).to_string())

    scores.to_csv(PROCESSED / "breach_model_scores.csv", index=False)
    pd.concat(curves).to_csv(PROCESSED / "breach_gains_curve.csv", index=False)
    imp.to_csv(PROCESSED / "breach_feature_importance.csv", index=False)
    tier_val.to_csv(PROCESSED / "risk_tier_validation.csv", index=False)
    g.to_csv(PROCESSED / "group_scorecard.csv", index=False)
    inc.to_csv(INTERIM / "labelled_incidents.csv", index=False)


if __name__ == "__main__":
    main()
