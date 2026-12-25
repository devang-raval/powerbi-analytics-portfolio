"""Valid days, day status, activity band, engagement tier and the fading-risk model.

Fading means 3 or fewer valid days in the next 7. Participants are held out as groups when scoring.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import (DISENGAGE_HORIZON, ENGAGEMENT_TIERS, FADE_MAX_DAYS, INTERIM, PROCESSED, RANDOM_STATE,
                    SHORT_SLEEP_H, STEP_BANDS, STRAIN_BPM, STRAIN_Z, WINDOW_DAYS)

FEATS = ["valid_last7", "valid_last14", "hours_worn", "hours_worn_last7", "study_day", "weekend", "ema_last7",
         "steps_vs_baseline", "sleep_tracked_last7", "steps_valid"]


def models():
    return {
        "Logistic regression": Pipeline([("i", SimpleImputer(strategy="median", add_indicator=True)),
                                         ("s", StandardScaler()), ("m", LogisticRegression(C=0.5, max_iter=2000))]),
        "Gradient boosting": HistGradientBoostingClassifier(learning_rate=0.05, max_iter=200, max_leaf_nodes=8,
                                                            min_samples_leaf=40, l2_regularization=1.0,
                                                            random_state=RANDOM_STATE),
    }


def cluster_boot_auc(y, p, groups, rng, n=500):
    ug = np.unique(groups)
    idx = {g: np.where(groups == g)[0] for g in ug}
    out = []
    for _ in range(n):
        s = np.concatenate([idx[g] for g in rng.choice(ug, len(ug), replace=True)])
        if y[s].min() != y[s].max():
            out.append(roc_auc_score(y[s], p[s]))
    return np.quantile(out, [0.025, 0.975])


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    d, pt = f["days"].copy(), f["participants"].copy()
    rng = np.random.default_rng(RANDOM_STATE)

    # day status
    raised = (d["rhr_z"] >= STRAIN_Z) & (d["rhr_dev"] >= STRAIN_BPM)
    short = d["short_sleep"] == 1
    has_rhr = d["rhr_z"].notna()
    d["day_status"] = np.select(
        [d["valid_day"] == 0, raised & short, raised, short, has_rhr | d["sleep_ok"].notna()],
        ["Not worn", "Raised heart rate + short night", "Raised resting heart rate", "Short night", "Normal"],
        "No baseline yet")
    status_order = ["Raised heart rate + short night", "Raised resting heart rate", "Short night", "Normal",
                    "No baseline yet", "Not worn"]
    v = d[d["valid_day"] == 1]
    val = (v.groupby("day_status").agg(days=("date", "size"), stress_score=("stress_score", "mean"),
                                       stress_days=("stress_score", "count"),
                                       tired_share=("TIRED", "mean"), tense_share=("TENSE/ANXIOUS", "mean"),
                                       rested_share=("RESTED/RELAXED", "mean"), mood_days=("TIRED", "count"),
                                       steps=("steps_valid", "median"))
           .reindex(status_order[:-1]).reset_index())
    print(val.round(3).to_string(index=False))

    # activity band
    cuts = [b[0] for b in STEP_BANDS] + [np.inf]
    d["activity_band"] = pd.cut(d["steps_valid"], cuts, right=False, labels=[b[1] for b in STEP_BANDS]).astype(str)
    d.loc[d["steps_valid"].isna(), "activity_band"] = "Not a valid day"

    # engagement tier
    a = pt["adherence"]
    pt["engagement_tier"] = np.select([a.isna(), a >= ENGAGEMENT_TIERS[0][0], a >= ENGAGEMENT_TIERS[1][0]],
                                      ["Never wore it", ENGAGEMENT_TIERS[0][1], ENGAGEMENT_TIERS[1][1]],
                                      "Low (under 50%)")
    print(pt["engagement_tier"].value_counts())

    # fading-risk model
    d["sleep_tracked_last7"] = (d.groupby("participant")["sleep_ok"]
                                .transform(lambda s: s.notna().astype(int).rolling(7, min_periods=1).sum()))
    d["fading_next7"] = np.where(d["valid_next7"].isna(), np.nan, (d["valid_next7"] <= FADE_MAX_DAYS).astype(float))
    m = d[(d["in_window"] == 1) & (d["study_day"] <= WINDOW_DAYS - DISENGAGE_HORIZON) & (d["valid_day"] == 1)
          & d["fading_next7"].notna()].reset_index(drop=True)
    X, y, grp = m[FEATS], m["fading_next7"].astype(int).values, m["participant"].values
    gkf = GroupKFold(n_splits=5)
    preds = {"Valid days in the last week (rule)": -m["valid_last7"].values + 1e-3 * -m["hours_worn_last7"].values}
    for name, mdl in models().items():
        oof = np.zeros(len(m))
        for tr, te in gkf.split(X, y, grp):
            mdl.fit(X.iloc[tr], y[tr])
            oof[te] = mdl.predict_proba(X.iloc[te])[:, 1]
        preds[name] = oof
    rows = []
    for name, p in preds.items():
        lo, hi = cluster_boot_auc(y, p, grp, rng)
        top = np.zeros(len(p), bool)
        top[np.argsort(-p, kind="stable")[:int(round(0.1 * len(p)))]] = True
        rows.append({"model": name, "auc": roc_auc_score(y, p), "auc_low": lo, "auc_high": hi,
                     "avg_precision": average_precision_score(y, p), "top_decile_fade_rate": y[top].mean(),
                     "top_decile_share_of_fades": y[top].sum() / y.sum(), "rows": len(y), "fades": int(y.sum()),
                     "participants": len(np.unique(grp)), "base_rate": y.mean()})
    ms = pd.DataFrame(rows)
    best = ms[~ms["model"].str.contains("rule")].sort_values("auc", ascending=False).iloc[0]["model"]
    ms["selected"] = ms["model"] == best
    print(ms.round(3).to_string(index=False))
    lr = models()["Logistic regression"].fit(X, y)
    coefs = pd.DataFrame({"feature": FEATS + [f"{c} missing" for c in X.columns[X.isna().any()]],
                          "coef_per_sd": lr.named_steps["m"].coef_[0]}).sort_values("coef_per_sd")
    print(coefs.round(3).to_string(index=False))

    # score every worn day
    final = models()[best].fit(X, y)
    d["fading_risk"] = np.nan
    worn = d["valid_day"] == 1
    d.loc[worn, "fading_risk"] = final.predict_proba(d.loc[worn, FEATS])[:, 1]
    key = m[["participant", "date"]].assign(oof=preds[best])
    d = d.merge(key, on=["participant", "date"], how="left")
    d["fading_score_source"] = np.where(d["oof"].notna(), "Out-of-fold", np.where(worn, "Final model", "Not scored"))
    d.loc[d["oof"].notna(), "fading_risk"] = d["oof"]
    d = d.drop(columns="oof")
    q = d.loc[d["fading_score_source"] == "Out-of-fold", "fading_risk"]
    hi_cut, mid_cut = q.quantile(0.9), q.quantile(0.7)
    d["fading_tier"] = np.select([d["fading_risk"].isna(), d["fading_risk"] >= hi_cut, d["fading_risk"] >= mid_cut],
                                 ["Not scored", "High", "Medium"], "Low")
    tv = (d[d["fading_score_source"] == "Out-of-fold"].groupby("fading_tier")
          .agg(days=("date", "size"), fade_rate=("fading_next7", "mean"), avg_risk=("fading_risk", "mean"))
          .reindex(["High", "Medium", "Low"]).reset_index())
    tv["cut_off"] = [hi_cut, mid_cut, 0.0]
    print(tv.round(3).to_string(index=False))

    val.to_csv(PROCESSED / "day_status_validation.csv", index=False)
    ms.to_csv(PROCESSED / "fading_model_scores.csv", index=False)
    coefs.to_csv(PROCESSED / "fading_model_coefficients.csv", index=False)
    tv.to_csv(PROCESSED / "fading_tier_validation.csv", index=False)
    pd.to_pickle({"days": d, "participants": pt, "hourly": f["hourly"], "surveys": f["surveys"]},
                 INTERIM / "labelled.pkl")


if __name__ == "__main__":
    main()
