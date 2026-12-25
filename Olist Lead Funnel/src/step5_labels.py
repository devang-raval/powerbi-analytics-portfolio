"""Lead tier (Hot / Warm / Cold) from a logistic regression, and seller value tier from rules.

Trained on Jan - Mar 2018 leads and tested on Apr - May.
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from config import HOT_SHARE, INTERIM, PROCESSED, VALUE_TIERS, WARM_SHARE

SPLIT_DATE = "2018-04-01"
SMOOTHING = 20  # a page needs ~20 leads before its own conversion outweighs the average


class PageRate:
    """Smoothed landing-page conversion."""

    def fit(self, pages, won):
        self.prior = won.mean()
        g = pd.DataFrame({"p": pages, "w": won}).groupby("p")["w"].agg(["sum", "count"])
        self.rate = (g["sum"] + SMOOTHING * self.prior) / (g["count"] + SMOOTHING)
        return self

    def transform(self, pages):
        return pages.map(self.rate).fillna(self.prior)  # new page -> average


def model_frame(df, page_rate):
    return pd.DataFrame({
        "origin_name": df["origin_name"],
        "contact_weekday": df["contact_weekday"],
        "lp_rate": page_rate.transform(df["landing_page"]),
        "lp_log_volume": np.log1p(df["lp_lead_volume"]),
    })


def build_model():
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), ["origin_name", "contact_weekday"])],
                            remainder="passthrough")
    return Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=1000, C=0.5))])


def tier(score, hot_cut, warm_cut):
    return np.select([score >= hot_cut, score >= warm_cut], ["Hot", "Warm"], "Cold")


def lead_tiers(lead):
    valid = lead[lead["is_valid_cohort"]].copy()
    train, test = valid[valid["first_contact_date"] < SPLIT_DATE], valid[valid["first_contact_date"] >= SPLIT_DATE]

    pr = PageRate().fit(train["landing_page"], train["is_won"])
    model = build_model().fit(model_frame(train, pr), train["is_won"])
    train_score = model.predict_proba(model_frame(train, pr))[:, 1]
    test_score = model.predict_proba(model_frame(test, pr))[:, 1]

    hot_cut = np.quantile(train_score, 1 - HOT_SHARE)
    warm_cut = np.quantile(train_score, 1 - HOT_SHARE - WARM_SHARE)
    test = test.assign(score=test_score, tier=tier(test_score, hot_cut, warm_cut))

    auc = roc_auc_score(test["is_won"], test_score)
    base = test["is_won"].mean()
    val = (test.groupby("tier").agg(leads=("mql_id", "size"), won=("is_won", "sum"), conversion=("is_won", "mean"))
           .reindex(["Hot", "Warm", "Cold"]).reset_index())
    val["lift_vs_average"] = val["conversion"] / base
    val["share_of_wins"] = val["won"] / val["won"].sum()
    val["test_auc"] = auc
    print(f"Out-of-time AUC: {auc:.3f}  (test conversion {base:.1%})")
    print(val.to_string(index=False))

    # refit on all valid leads, keep the same cut-offs
    pr_all = PageRate().fit(valid["landing_page"], valid["is_won"])
    final = build_model().fit(model_frame(valid, pr_all), valid["is_won"])
    score = final.predict_proba(model_frame(lead, pr_all))[:, 1]
    lead["lead_score"] = score.round(4)
    lead["lead_tier"] = np.where(lead["is_valid_cohort"], tier(score, hot_cut, warm_cut), "Not scored (pre-2018)")

    coefs = pd.DataFrame({"feature": final.named_steps["pre"].get_feature_names_out(),
                          "coefficient": final.named_steps["lr"].coef_[0]}).sort_values("coefficient")
    return lead, val, coefs


def seller_tiers(seller):
    def label(row):
        if not row["has_full_window"]:
            return "Too new to rate"
        if row["gmv_90d"] == 0:
            return "Dormant"
        for cut, name in VALUE_TIERS:
            if row["gmv_90d"] < cut:
                return name
    seller["value_tier"] = seller.apply(label, axis=1)
    return seller


def lead_status(row):
    if not row["is_won"]:
        return "Not converted"
    return {"Dormant": "Won - no sale in 90 days", "Too new to rate": "Won - too new to rate"}.get(
        row["value_tier"], "Won - sold in 90 days")


def main():
    lead = pd.read_csv(INTERIM / "feat_lead.csv", parse_dates=["first_contact_date", "won_date", "cohort_month"])
    seller = pd.read_csv(INTERIM / "feat_seller.csv", parse_dates=["won_date", "first_sale"])

    lead, validation, coefs = lead_tiers(lead)
    seller = seller_tiers(seller)
    lead = lead.merge(seller[["mql_id", "value_tier"]], on="mql_id", how="left")
    lead["lead_status"] = lead.apply(lead_status, axis=1)

    print("\n", seller["value_tier"].value_counts().to_string())
    lead.to_csv(INTERIM / "labelled_lead.csv", index=False)
    seller.to_csv(INTERIM / "labelled_seller.csv", index=False)
    validation.to_csv(PROCESSED / "lead_tier_validation.csv", index=False)
    coefs.to_csv(PROCESSED / "lead_score_coefficients.csv", index=False)


if __name__ == "__main__":
    main()
