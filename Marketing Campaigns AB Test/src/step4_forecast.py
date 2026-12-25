"""A/B test result with a rollout forecast, and what a cap on calls per customer would cost.

The lift is also re-weighted so both groups have the same mix of day and exposure.
"""
import numpy as np
import pandas as pd
from scipy import stats

from config import ALPHA, BOOTSTRAPS, CALL_CAPS, INTERIM, PROCESSED, RANDOM_STATE, ROLLOUT_USERS

Z = stats.norm.ppf(1 - ALPHA / 2)


def two_prop(ca, na, cb, nb):
    pa, pb = ca / na, cb / nb
    pool = (ca + cb) / (na + nb)
    z = (pa - pb) / np.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    se = np.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    return {"p_ad": pa, "p_psa": pb, "abs_lift": pa - pb, "rel_lift": pa / pb - 1, "z": z,
            "p_value": 2 * stats.norm.sf(abs(z)), "ci_low": pa - pb - Z * se, "ci_high": pa - pb + Z * se}


def ab_readout(a):
    rng = np.random.default_rng(RANDOM_STATE)
    g = a.groupby("group")["converted"].agg(["sum", "size"])
    ca, na, cb, nb = g.loc["ad", "sum"], g.loc["ad", "size"], g.loc["psa", "sum"], g.loc["psa", "size"]
    r = two_prop(ca, na, cb, nb)
    r.update({"users_ad": na, "users_psa": nb, "conv_ad": ca, "conv_psa": cb})
    pa_d = rng.beta(1 + ca, 1 + na - ca, 200_000)
    pb_d = rng.beta(1 + cb, 1 + nb - cb, 200_000)
    r["prob_ad_better"] = float((pa_d > pb_d).mean())
    r["rel_lift_cred_low"], r["rel_lift_cred_high"] = np.quantile(pa_d / pb_d - 1, [0.025, 0.975])

    # PSA rate per day x exposure cell, weighted by the ad group's mix
    cell = a.groupby(["most_ads_day", "ads_band", "group"])["converted"].agg(["sum", "size"]).unstack("group")
    cell = cell.dropna()
    w = cell[("size", "ad")] / cell[("size", "ad")].sum()
    pb_cell = cell[("sum", "psa")] / cell[("size", "psa")]
    pa_cell = cell[("sum", "ad")] / cell[("size", "ad")]
    pb_adj = float((w * pb_cell).sum())
    pa_adj = float((w * pa_cell).sum())
    var_b = float((w ** 2 * pb_cell * (1 - pb_cell) / cell[("size", "psa")]).sum())
    var_a = float((w ** 2 * pa_cell * (1 - pa_cell) / cell[("size", "ad")]).sum())
    se = np.sqrt(var_a + var_b)
    r.update({"p_psa_adjusted": pb_adj, "p_ad_adjusted": pa_adj, "abs_lift_adjusted": pa_adj - pb_adj,
              "rel_lift_adjusted": pa_adj / pb_adj - 1, "adj_ci_low": pa_adj - pb_adj - Z * se,
              "adj_ci_high": pa_adj - pb_adj + Z * se, "adj_coverage_ad_users": float(cell[("size", "ad")].sum() / na)})

    # smallest lift this split could detect (80% power)
    p0 = cb / nb
    se0 = np.sqrt(p0 * (1 - p0) * (1 / na + 1 / nb))
    r["mde_abs"] = (Z + stats.norm.ppf(0.8)) * se0
    r["mde_rel"] = r["mde_abs"] / p0

    # rollout forecast
    r["incremental_conv_in_test"] = (r["p_ad"] - r["p_psa"]) * na
    r["rollout_users"] = ROLLOUT_USERS
    r["rollout_extra_conv"] = r["abs_lift_adjusted"] * ROLLOUT_USERS
    r["rollout_extra_low"] = r["adj_ci_low"] * ROLLOUT_USERS
    r["rollout_extra_high"] = r["adj_ci_high"] * ROLLOUT_USERS
    return pd.DataFrame([r])


def segment_lift(a, by):
    rows = []
    for k, t in a.groupby(by):
        g = t.groupby("group")["converted"].agg(["sum", "size"])
        if {"ad", "psa"} <= set(g.index) and g.loc["psa", "size"] >= 200:
            r = two_prop(g.loc["ad", "sum"], g.loc["ad", "size"], g.loc["psa", "sum"], g.loc["psa", "size"])
            r.update({by: k, "users_ad": int(g.loc["ad", "size"]), "users_psa": int(g.loc["psa", "size"])})
            rows.append(r)
    out = pd.DataFrame(rows)
    out["share_of_incremental"] = (out["abs_lift"] * out["users_ad"]) / (out["abs_lift"] * out["users_ad"]).sum()
    return out


def cap_policy(b, label):
    """Per-attempt conversion and what each cap on calls would have kept."""
    rng = np.random.default_rng(RANDOM_STATE)
    calls = b["campaign"].to_numpy()
    sub = b["subscribed"].to_numpy()

    def run(c, s):
        out = []
        tot_calls, tot_conv = c.sum(), s.sum()
        for cap in CALL_CAPS:
            made = np.minimum(c, cap).sum()
            kept = (s & (c <= cap)).sum()
            out.append((cap, made, kept, made / tot_calls, kept / max(tot_conv, 1)))
        return out

    base = run(calls, sub)
    boots = np.array([[x[4] for x in run(calls[i], sub[i])]
                      for i in (rng.integers(0, len(calls), len(calls)) for _ in range(BOOTSTRAPS))])
    lo, hi = np.quantile(boots, [0.1, 0.9], axis=0)
    pol = pd.DataFrame(base, columns=["max_calls", "calls_made", "subscriptions_kept", "share_of_calls",
                                      "share_of_subscriptions"])
    pol["calls_saved_share"] = 1 - pol["share_of_calls"]
    pol["subscriptions_lost_share"] = 1 - pol["share_of_subscriptions"]
    pol["kept_low"], pol["kept_high"] = lo, hi
    pol["subs_per_100_calls"] = pol["subscriptions_kept"] / pol["calls_made"] * 100
    pol["period"] = label

    # hazard: P(subscribe on call k | still being called at k)
    k = np.arange(1, 16)
    reach = np.array([(calls >= i).sum() for i in k])
    conv = np.array([((calls == i) & (sub == 1)).sum() for i in k])
    hz = pd.DataFrame({"attempt": k, "customers_reached": reach, "subscribed_on_this_call": conv,
                       "conversion_on_this_call": conv / np.maximum(reach, 1), "period": label})
    return pol, hz


def main():
    a = pd.read_pickle(INTERIM / "ab_features.pkl")
    summary = ab_readout(a)
    by_band = segment_lift(a, "ads_band")
    by_day = segment_lift(a, "most_ads_day")
    by_part = segment_lift(a, "daypart")
    cube = (a.groupby(["group", "most_ads_day", "most_ads_hour", "daypart", "ads_band", "ads_band_sort"])
            ["converted"].agg(users="size", conversions="sum").reset_index())
    assert cube["users"].sum() == len(a)

    b = pd.read_pickle(INTERIM / "bank_features.pkl")
    pols, hzs = [], []
    for label, t in [("All calls", b)] + list(b.groupby("period")):
        p, h = cap_policy(t, label)
        pols.append(p)
        hzs.append(h)
    pol, hz = pd.concat(pols), pd.concat(hzs)

    summary.round(6).to_csv(PROCESSED / "ab_summary.csv", index=False)
    by_band.round(6).to_csv(PROCESSED / "ab_lift_by_exposure.csv", index=False)
    by_day.round(6).to_csv(PROCESSED / "ab_lift_by_day.csv", index=False)
    by_part.round(6).to_csv(PROCESSED / "ab_lift_by_daypart.csv", index=False)
    cube.to_csv(PROCESSED / "fact_ab_cube.csv", index=False)
    pol.round(4).to_csv(PROCESSED / "call_cap_policy.csv", index=False)
    hz.round(4).to_csv(PROCESSED / "call_attempt_conversion.csv", index=False)

    s = summary.iloc[0]
    print(f"ad {s.p_ad:.4%} vs psa {s.p_psa:.4%}; lift {s.rel_lift:.1%} (p={s.p_value:.2g}); adjusted "
          f"{s.rel_lift_adjusted:.1%} [{s.adj_ci_low:.4%}, {s.adj_ci_high:.4%}]; P(ad better) {s.prob_ad_better:.4f}; "
          f"MDE {s.mde_rel:.1%}; incremental {s.incremental_conv_in_test:,.0f}; per 1M {s.rollout_extra_conv:,.0f} "
          f"[{s.rollout_extra_low:,.0f}, {s.rollout_extra_high:,.0f}]")
    print(by_band[["ads_band", "p_ad", "p_psa", "rel_lift", "p_value", "share_of_incremental"]].round(4).to_string())
    print(pol[pol["period"] != "All calls"].round(3).to_string())


if __name__ == "__main__":
    main()
