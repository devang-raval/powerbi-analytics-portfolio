"""Monthly revenue from today's customers over the next 12 months.

The file is a single snapshot, so Kaplan-Meier curves on tenure give each customer's chance of staying.
Churned = left at that tenure, active = still running (see DQ-06). Checked on a 25% holdout.
"""
import numpy as np
import pandas as pd

from config import BOOTSTRAPS, FORECAST_MONTHS, INTERIM, PROCESSED, RANDOM_STATE

MAX_T = 72 + FORECAST_MONTHS + 1


def km_hazard(tenure, event):
    """Monthly hazard h(t) = churned at t / still around at t, extended past the data with the last-12-month mean."""
    t = np.arange(0, MAX_T)
    at_risk = np.array([(tenure >= k).sum() for k in t], float)
    deaths = np.array([((tenure == k) & (event == 1)).sum() for k in t], float)
    h = np.divide(deaths, at_risk, out=np.zeros_like(deaths), where=at_risk > 0)
    tail = h[61:73][at_risk[61:73] > 30].mean() if (at_risk[61:73] > 30).any() else h[h > 0].mean()
    h[73:] = tail
    return h


def survival(h):
    return np.cumprod(1 - h)


def project(active, hazards):
    """Expected MRR for months 1..12, and each customer's expected 12-month revenue."""
    months = np.arange(1, FORECAST_MONTHS + 1)
    surv_k = np.zeros((len(active), FORECAST_MONTHS))
    for contract, h in hazards.items():
        m = (active["Contract"] == contract).to_numpy()
        tau = active.loc[m, "tenure"].to_numpy()
        # chance of still being active k months from now
        idx = tau[:, None] + months[None, :]
        surv_k[m] = np.cumprod(1 - h[idx], axis=1)
    mrr = (surv_k * active["MonthlyCharges"].to_numpy()[:, None]).sum(axis=0)
    per_customer = (surv_k * active["MonthlyCharges"].to_numpy()[:, None]).sum(axis=1)
    return mrr, per_customer, surv_k[:, -1]


def main():
    d = pd.read_csv(INTERIM / "feat_customers.csv")
    contracts = sorted(d["Contract"].unique())

    # Validation of the hazards on held-out customers
    rng = np.random.default_rng(RANDOM_STATE)
    test = rng.random(len(d)) < 0.25
    tr, te = d[~test], d[test]
    rows = []
    for c in contracts:
        h = km_hazard(tr.loc[tr.Contract == c, "tenure"].to_numpy(), tr.loc[tr.Contract == c, "churned"].to_numpy())
        H = np.cumsum(h)                                   # cumulative hazard up to tenure t
        g = te[te.Contract == c]
        rows.append({"contract": c, "test_customers": len(g), "actual_churners": int(g["churned"].sum()),
                     "expected_churners": round(float(H[g["tenure"].to_numpy()].sum()), 1)})
    val = pd.DataFrame(rows)
    val.loc[len(val)] = ["All", val.test_customers.sum(), val.actual_churners.sum(), round(val.expected_churners.sum(), 1)]
    val["error_pct"] = val["expected_churners"] / val["actual_churners"] - 1
    print(val.to_string(index=False))

    # Final curves on everyone
    hazards = {c: km_hazard(d.loc[d.Contract == c, "tenure"].to_numpy(), d.loc[d.Contract == c, "churned"].to_numpy())
               for c in contracts}
    surv_rows = []
    for c, h in hazards.items():
        s = survival(h)
        n = np.array([((d.Contract == c) & (d.tenure >= k)).sum() for k in range(73)])
        surv_rows += [{"contract": c, "tenure_month": k, "hazard": h[k], "survival": s[k], "at_risk": int(n[k])}
                      for k in range(73)]
    surv = pd.DataFrame(surv_rows)

    active = d[d["churned"] == 0].reset_index(drop=True)
    mrr, per_cust, p12 = project(active, hazards)

    # 80% band: bootstrap the curves and simulate who leaves
    boot = np.zeros((BOOTSTRAPS, FORECAST_MONTHS))
    charges = active["MonthlyCharges"].to_numpy()
    months = np.arange(1, FORECAST_MONTHS + 1)
    for b in range(BOOTSTRAPS):
        r = np.random.default_rng(RANDOM_STATE + b)
        s = d.sample(len(d), replace=True, random_state=RANDOM_STATE + b)
        h_month = np.zeros((len(active), FORECAST_MONTHS))
        for c in contracts:
            hb = km_hazard(s.loc[s.Contract == c, "tenure"].to_numpy(), s.loc[s.Contract == c, "churned"].to_numpy())
            m = (active["Contract"] == c).to_numpy()
            h_month[m] = hb[active.loc[m, "tenure"].to_numpy()[:, None] + months[None, :]]
        alive = np.cumprod(r.random(h_month.shape) >= h_month, axis=1)
        boot[b] = (alive * charges[:, None]).sum(axis=0)
    lo, hi = np.quantile(boot, [0.1, 0.9], axis=0)

    by_contract = []
    for c in contracts:
        m = (active["Contract"] == c).to_numpy()
        mc, _, _ = project(active[m].reset_index(drop=True), {c: hazards[c]})
        by_contract += [{"month": k + 1, "contract": c, "expected_mrr": mc[k]} for k in range(FORECAST_MONTHS)]
    fc = pd.DataFrame({"month": np.arange(1, FORECAST_MONTHS + 1), "expected_mrr": mrr, "mrr_low": lo, "mrr_high": hi})
    fc["mrr_retained_pct"] = fc["expected_mrr"] / active["MonthlyCharges"].sum()

    active["exp_revenue_12m"] = per_cust
    active["p_active_in_12m"] = p12
    active[["customerID", "exp_revenue_12m", "p_active_in_12m"]].to_csv(INTERIM / "customer_projection.csv", index=False)
    val.to_csv(PROCESSED / "survival_validation.csv", index=False)
    surv.to_csv(PROCESSED / "fact_survival_curve.csv", index=False)
    fc.to_csv(PROCESSED / "fact_mrr_forecast.csv", index=False)
    pd.DataFrame(by_contract).to_csv(PROCESSED / "fact_mrr_forecast_by_contract.csv", index=False)
    start = active["MonthlyCharges"].sum()
    print(f"\nActive MRR today ${start:,.0f} -> month 12 ${mrr[-1]:,.0f} ({mrr[-1] / start - 1:+.1%}); "
          f"12-month revenue ${mrr.sum():,.0f} (80% band ${lo.sum():,.0f} - ${hi.sum():,.0f})")


if __name__ == "__main__":
    main()
