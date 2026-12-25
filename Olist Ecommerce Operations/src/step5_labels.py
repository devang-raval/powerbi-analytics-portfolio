"""Late-delivery risk, review sentiment and complaint topics.

The risk model uses what is known when an order is approved: trained before Apr 2018, tested on Apr - Aug.
Topics are keyword rules on the Portuguese review text.
"""
import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from config import INTERIM, PROCESSED, RISK_SPLIT_DATE, RISK_TIERS

NUMERIC = ["distance_km", "promised_days", "freight_value", "freight_ratio", "items_value", "total_weight_g",
           "n_items", "n_sellers", "approval_hours", "seller_prior_late_rate", "seller_prior_orders",
           "purchase_month", "purchase_hour"]
CATEGORICAL = ["customer_state", "main_seller_state", "main_category", "purchase_weekday", "payment_type",
               "same_state"]

# Keywords are matched on lower-case text with accents removed.
TOPICS = {
    "Not received": r"nao recebi|nao chegou|ainda nao rece|nao foi entregue|nao entreg|cade (?:o|meu)|nunca chegou|aguardando",
    "Late delivery": r"atras|demor|fora do prazo|apos o prazo|depois do prazo|passou do prazo|ultrapass",
    "Wrong or missing item": r"errad|diferente|trocad|falt(?:ou|ando|a um|a o)|incomplet|veio (?:so|apenas|somente)"
                             r"|recebi (?:so|apenas|somente)|so (?:veio|recebi)|outro produto",
    "Damaged or defective": r"defeit|quebrad|danific|avariad|nao funciona|parou de funcionar|estragad|rasgad|amassad|vazad",
    "Poor quality": r"qualidade (?:ruim|pessima|baixa|inferior)|pessima qualidade|baixa qualidade|material (?:fraco|ruim)"
                    r"|muito fino|frag(?:il|eis)|nao (?:e|eh) (?:o|como) (?:da foto|anunciad)",
    "Seller or support": r"vendedor|atendimento|nao respond|sem resposta|contato|reclama|sac\b|devolu|reembols|estorn",
    "Praised delivery": r"antes do prazo|chegou rapid|entrega rapid|super rapid|rapidez|bem rapid|dentro do prazo|no prazo",
}


def normalise(text):
    t = unicodedata.normalize("NFKD", str(text).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t)


def topic_labels(orders):
    """Complaint topics only count on 1-3 star reviews ("recomendo o vendedor" is not a complaint);
    praise only counts on 4-5 stars."""
    txt = orders["comment"].fillna("").map(normalise)
    has_text = orders["has_comment"].fillna(False).astype(bool)
    complaint = orders["review_score"] <= 3
    for name, pattern in TOPICS.items():
        col = "topic_" + re.sub(r"\W+", "_", name.lower()).strip("_")
        scope = ~complaint if name == "Praised delivery" else complaint
        orders[col] = txt.str.contains(pattern, regex=True) & has_text & scope.fillna(False)
    orders["mentions_strike"] = txt.str.contains(r"\bgreve", regex=True) & has_text
    return orders


def topic_validation(o):
    """Does each topic line up with what actually happened to the order?"""
    rows = []
    cols = [c for c in o.columns if c.startswith("topic_")]
    commented = o[o["has_comment"].fillna(False) & o["is_delivery_scored"]]
    neg = commented[commented["review_score"] <= 2]
    for c in cols:
        hit = commented[commented[c]]
        rows.append({"topic": c.replace("topic_", "").replace("_", " ").capitalize(),
                     "reviews_tagged": len(hit),
                     "share_of_negative_reviews": neg[c].mean(),
                     "avg_score_when_tagged": hit["review_score"].mean(),
                     "late_rate_when_tagged": hit["is_late"].mean(),
                     "late_rate_all_commented": commented["is_late"].mean()})
    return pd.DataFrame(rows).sort_values("share_of_negative_reviews", ascending=False)


def risk_model(o):
    data = o[o["is_delivery_scored"] & o["in_analysis_window"] & o["main_seller_id"].notna()].copy()
    data["same_state"] = data["same_state"].astype(str)
    X = data[NUMERIC + CATEGORICAL].copy()
    for c in CATEGORICAL:
        X[c] = X[c].astype("category")
    y = data["is_late"].astype(int)
    train = data["order_purchase_timestamp"] < RISK_SPLIT_DATE

    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                         min_samples_leaf=100, l2_regularization=1.0,
                                         categorical_features="from_dtype", random_state=42)
    clf.fit(X[train], y[train])
    p_train, p_test = clf.predict_proba(X[train])[:, 1], clf.predict_proba(X[~train])[:, 1]
    cuts = {name: np.quantile(p_train, 1 - share) for share, name in RISK_TIERS}

    def tier(p):
        return np.select([p >= cuts["High"], p >= cuts["Medium"]], ["High", "Medium"], "Low")

    test = data[~train].assign(risk=p_test, tier=tier(p_test))
    auc, ap = roc_auc_score(y[~train], p_test), average_precision_score(y[~train], p_test)
    val = (test.groupby("tier").agg(orders=("order_id", "size"), late=("is_late", "sum"), late_rate=("is_late", "mean"))
           .reindex(["High", "Medium", "Low"]).reset_index())
    val["share_of_late_orders"] = val["late"] / val["late"].sum()
    val["lift_vs_average"] = val["late_rate"] / test["is_late"].mean()
    val["test_auc"], val["test_avg_precision"], val["test_base_rate"] = auc, ap, test["is_late"].mean()
    print(f"late-risk model: out-of-time AUC {auc:.3f}, avg precision {ap:.3f} (base rate {test.is_late.mean():.1%})")
    print(val.round(3).to_string(index=False))

    # permutation importance on the test set
    from sklearn.inspection import permutation_importance
    sample = X[~train].sample(min(8000, (~train).sum()), random_state=1)
    imp = permutation_importance(clf, sample, y.loc[sample.index], scoring="roc_auc", n_repeats=5, random_state=1)
    importance = (pd.DataFrame({"feature": sample.columns, "auc_drop": imp.importances_mean})
                  .sort_values("auc_drop", ascending=False))

    # score every order with the training-period model
    all_X = o[NUMERIC + CATEGORICAL].copy()
    all_X["same_state"] = all_X["same_state"].astype(str)
    for c in CATEGORICAL:
        cats = X[c].cat.categories
        all_X[c] = pd.Categorical(all_X[c].where(all_X[c].isin(cats)), categories=cats)  # unseen -> missing
    scorable = o["main_seller_id"].notna() & o["is_delivery_scored"]
    o["late_risk_score"] = np.nan
    o.loc[scorable, "late_risk_score"] = clf.predict_proba(all_X[scorable])[:, 1].round(4)
    o["late_risk_tier"] = np.where(scorable, tier(o["late_risk_score"].fillna(0)), "Not scored")
    o["risk_sample"] = np.where(~scorable, "Not scored",
                                np.where(o["order_purchase_timestamp"] < RISK_SPLIT_DATE, "Train", "Test"))
    return o, val, importance


def main():
    o = pd.read_csv(INTERIM / "feat_orders.csv", parse_dates=[
        "order_purchase_timestamp", "order_delivered_customer_date", "purchase_date"])
    o["sentiment"] = pd.cut(o["review_score"], [0, 2, 3, 5], labels=["Negative", "Neutral", "Positive"]).astype(str)
    o.loc[o["review_score"].isna(), "sentiment"] = "No review"
    o = topic_labels(o)
    o, val, importance = risk_model(o)
    tv = topic_validation(o)
    print("\n", tv.round(3).to_string(index=False))

    o.to_csv(INTERIM / "labelled_orders.csv", index=False)
    val.to_csv(PROCESSED / "late_risk_validation.csv", index=False)
    importance.to_csv(PROCESSED / "late_risk_feature_importance.csv", index=False)
    tv.to_csv(PROCESSED / "topic_validation.csv", index=False)


if __name__ == "__main__":
    main()
