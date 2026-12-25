"""Labels: rep attainment, how realistic each target is, reseller status and product margin.

A reseller is overdue after 1.5x its own usual gap between orders and dormant after 180 days.
"""
import numpy as np
import pandas as pd
from scipy import stats

from config import ABC, ATTAIN_TIERS, DORMANT_DAYS, INTERIM, MARGIN_TIERS, OVERDUE_FACTOR, PROCESSED, \
    REALISM_TIERS


def tier(x, cuts, default):
    out = np.full(len(x), default, dtype=object)
    for cut, name in reversed(cuts):
        out[np.asarray(x) >= cut] = name
    out[pd.isna(x)] = None
    return out


def main():
    f = pd.read_pickle(INTERIM / "features.pkl")
    rm, sp, rs, p, s = f["rep_month"], f["salesperson"], f["reseller"], f["product"], f["sales"]
    dir_key = 277

    # rep attainment by fiscal year, months with actuals only
    a = rm[(rm["has_actuals"] == 1) & (rm["EmployeeKey"] != dir_key)]
    ry = a.groupby(["EmployeeKey", "fiscal_year"]).agg(actual=("actual", "sum"), target=("Target", "sum"),
                                                       months=("month_start", "nunique")).reset_index()
    ry = ry[ry["target"] > 0]
    ry["attainment"] = ry["actual"] / ry["target"]
    ry["attainment_tier"] = tier(ry["attainment"], ATTAIN_TIERS, "Below target")
    full_t = rm[rm["EmployeeKey"] != dir_key].groupby(["EmployeeKey", "fiscal_year"])["Target"].sum()
    prev = ry.set_index(["EmployeeKey", "fiscal_year"])["actual"]
    ry["full_year_target"] = ry.set_index(["EmployeeKey", "fiscal_year"]).index.map(full_t).values
    ry["prev_year_actual"] = [prev.get((k, y - 1), np.nan) for k, y in zip(ry["EmployeeKey"], ry["fiscal_year"])]
    ry["target_vs_prev_actual"] = ry["full_year_target"] / ry["prev_year_actual"]
    ry["target_realism"] = tier(ry["target_vs_prev_actual"], REALISM_TIERS, "Achievable (<1.2x)")
    ry = ry.merge(sp[["EmployeeKey", "Salesperson", "Title"]], on="EmployeeKey")
    reps = ry[ry["Title"] == "Sales Representative"].dropna(subset=["prev_year_actual"])
    rho, pval = stats.spearmanr(reps["full_year_target"], reps["prev_year_actual"])
    growth = reps.groupby("fiscal_year").apply(lambda t: t["full_year_target"].sum() / t["prev_year_actual"].sum(),
                                               include_groups=False)
    realism = pd.DataFrame({"fiscal_year": growth.index, "target_vs_prev_actual_total": growth.values,
                            "spearman_target_vs_prev_actual": rho, "spearman_p": pval, "rep_years": len(reps)})
    print(ry[ry.fiscal_year == 2020][["Salesperson", "actual", "target", "attainment", "attainment_tier",
                                      "target_vs_prev_actual", "target_realism"]].round(2).to_string(index=False))
    print(realism.round(3).to_string(index=False))

    # reseller ABC + status against its own rhythm
    rs = rs.copy()
    co_gap = rs["median_gap_days"].median()
    rs["usual_gap_days"] = rs["median_gap_days"].fillna(co_gap)
    act = rs["sales"].notna()
    order = rs.loc[act].sort_values("sales", ascending=False)
    cum = order["sales"].cumsum() / order["sales"].sum()
    rs.loc[order.index, "abc"] = np.where(cum <= ABC[0][0], "A", np.where(cum <= ABC[1][0], "B", "C"))
    rs.loc[~act, "abc"] = "No sales"
    rs["status"] = np.select([~act, rs["days_since_last"] > DORMANT_DAYS,
                              rs["days_since_last"] > OVERDUE_FACTOR * rs["usual_gap_days"]],
                             ["Never ordered", "Dormant", "Overdue"], "Active")
    last12 = s.merge(rs[["ResellerKey", "last_order"]], on="ResellerKey")
    last12 = last12[last12["OrderDate"] > last12["last_order"] - pd.Timedelta(days=365)]
    rs["annual_run_rate"] = rs["ResellerKey"].map(last12.groupby("ResellerKey")["Sales"].sum())
    rs["next_order_due"] = rs["last_order"] + pd.to_timedelta(rs["usual_gap_days"], unit="D")
    st = rs.groupby(["status"]).agg(resellers=("ResellerKey", "size"), run_rate=("annual_run_rate", "sum")).reset_index()
    print(rs.groupby(["abc", "status"]).size().unstack(fill_value=0))
    print(st.round(0).to_string(index=False))

    # product margin tier at list price
    p = p.copy()
    p["margin_tier"] = np.where(p["sold"] == 0, "Not sold",
                                tier(p["list_margin_pct"].fillna(0), [(MARGIN_TIERS[1][0], "Healthy (10%+)"),
                                                                      (MARGIN_TIERS[0][0], "Thin (0-10%)")],
                                     "Loss at list price"))
    print(p.groupby(["Category", "margin_tier"]).size().unstack(fill_value=0))

    ry.round(4).to_csv(PROCESSED / "rep_fy_attainment.csv", index=False)
    realism.round(4).to_csv(PROCESSED / "target_realism.csv", index=False)
    pd.to_pickle({**f, "reseller": rs, "product": p, "rep_year": ry}, INTERIM / "labelled.pkl")



if __name__ == "__main__":
    main()
