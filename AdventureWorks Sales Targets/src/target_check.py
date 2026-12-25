"""Six monthly targets look like they have an extra zero. This recalculates attainment without it.

The processed CSVs are not changed. Run after the pipeline: python target_check.py
"""
import json

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import PROCESSED, REPORTS
from step6_analysis import BLUE, BLUE_L, GREEN, GREY, INK2, ORANGE, PCT, USD_M, save, titled

SUSPECT_FROM = 9_000_000  # targets this big are ~10x the months around them
LAST_ACTUAL = pd.Timestamp("2020-05-01")


def main():
    t = pd.read_csv(PROCESSED / "fact_target.csv", parse_dates=["month_start"])
    s = pd.read_csv(PROCESSED / "fact_sales.csv", usecols=["EmployeeKey", "fiscal_year", "month_start", "sales"],
                    parse_dates=["month_start"])
    sp = pd.read_csv(PROCESSED / "dim_salesperson.csv")[["EmployeeKey", "Salesperson", "role"]]
    land = pd.read_csv(PROCESSED / "fy_landing.csv").set_index("fiscal_year")
    proj = pd.read_csv(PROCESSED / "rep_fy2021_projection.csv").set_index("EmployeeKey")
    t["fixed"] = t["target"].where(t["target"] < SUSPECT_FROM, t["target"] / 10)
    t = t.merge(sp, on="EmployeeKey")
    out = {"changed_rows": t.loc[t["fixed"] != t["target"], ["Salesperson", "month_start", "target", "fixed"]]
           .assign(month_start=lambda d: d["month_start"].dt.strftime("%Y-%m")).to_dict("records")}

    # Company target: how closely does it follow sales, month by month?
    c = t[t["is_company_target"] == 1]
    month = pd.DataFrame({"sales": s.groupby("month_start")["sales"].sum(),
                          "target": c.set_index("month_start")["target"],
                          "fixed": c.set_index("month_start")["fixed"]}).dropna()
    sep = month.index == pd.Timestamp("2019-09-01")
    out["median_sales_vs_target_other_months"] = round(float((month["sales"] / month["target"])[~sep].median()), 4)
    out["sep_2019_sales_vs_target"] = {k: round(float((month["sales"] / month[k])[sep].iloc[0]), 4)
                                       for k in ("target", "fixed")}
    fy = s.groupby("fiscal_year")["sales"].sum()
    actual = {2018: fy[2018], 2019: fy[2019], 2020: land.loc[2020, "landing"], 2021: land.loc[2021, "landing"]}
    todate = c[(c["fiscal_year"] == 2020) & (c["month_start"] <= LAST_ACTUAL)]
    out["company"] = {str(y): {"sales_or_landing": round(float(v)),
                               **{k: round(float(c.loc[c.fiscal_year == y, k].sum())) for k in ("target", "fixed")},
                               "attainment_as_recorded": round(float(v / c.loc[c.fiscal_year == y, "target"].sum()), 4),
                               "attainment_fixed": round(float(v / c.loc[c.fiscal_year == y, "fixed"].sum()), 4)}
                      for y, v in actual.items()}
    out["fy2020_to_may"] = {k: round(float(fy[2020] / todate[k].sum()), 4) for k in ("target", "fixed")}
    f21 = c.loc[c.fiscal_year == 2021, "fixed"].sum()
    out["fy2021_range_fixed"] = [round(float(land.loc[2021, k] / f21), 4) for k in ("low", "high")]

    # Reps: quotas against the company target, stretch and attainment
    r = t[t["role"] == "Sales rep"]
    out["rep_quotas_vs_company"] = {
        str(y): {k: round(float(r.loc[r.fiscal_year == y, k].sum() / c.loc[c.fiscal_year == y, k].sum()), 2)
                 for k in ("target", "fixed")} for y in (2018, 2019, 2020, 2021)}
    sales = s.groupby(["EmployeeKey", "fiscal_year"])["sales"].sum()
    rows = []
    for y in (2019, 2020):
        for (k, who, role), g in t[(t.fiscal_year == y) & (t.is_company_target == 0)].groupby(
                ["EmployeeKey", "Salesperson", "role"]):
            had = ((t.EmployeeKey == k) & (t.fiscal_year == y - 1)).any()  # had a quota but sold nothing = 0, not missing
            got, prev = sales.get((k, y), np.nan), sales.get((k, y - 1), 0.0 if had else np.nan)
            rows.append({"year": y, "Salesperson": who, "role": role, "actual": got, "prev": prev,
                         "full_year_target": g["fixed"].sum(),
                         "attainment": got / g.loc[g.month_start <= LAST_ACTUAL, "fixed"].sum(),
                         "stretch": g["fixed"].sum() / prev if prev else np.nan})
    d = pd.DataFrame(rows)
    both = d[d.role == "Sales rep"].dropna(subset=["prev", "actual"])  # reps only, as in step5_labels.py
    rho_all = stats.spearmanr(both["full_year_target"], both["prev"])
    r20 = d[(d.year == 2020) & (d.role == "Sales rep")]
    pts = r20.dropna(subset=["stretch"])
    rho = stats.spearmanr(pts["stretch"], pts["attainment"])
    out["target_vs_prev_sales_rep_years"] = {"rho": round(rho_all.statistic, 4), "p": round(rho_all.pvalue, 4),
                                                 "rep_years": len(both)}
    out["target_multiple_of_prev_sales"] = {
        str(y): round(float(g["full_year_target"].sum() / g["prev"].sum()), 2) for y, g in both.groupby("year")}
    out["fy2020_stretch_vs_attainment"] = {"rho": round(rho.statistic, 4), "p": round(rho.pvalue, 4), "reps": len(pts)}
    out["fy2020_reps"] = r20.round(4).drop(columns=["year", "role"]).replace({np.nan: None}).to_dict("records")
    out["fy2020_tiers"] = {"on_target": int((r20.attainment >= 1).sum()),
                           "near": int(r20.attainment.between(0.8, 1, inclusive="left").sum()),
                           "below": int((r20.attainment < 0.8).sum())}
    p = proj.join(t[(t.fiscal_year == 2021) & (t.role == "Sales rep")].groupby("EmployeeKey")["fixed"].sum(), how="inner")
    p["att"] = p["fy2021_forecast"] / p["fixed"]
    out["fy2021_rep_projection"] = p.sort_values("att")[["Salesperson", "att"]].round(4).to_dict("records")

    # Charts
    yrs = list(actual); x = np.arange(4); tgt = [c.loc[c.fiscal_year == y, "fixed"].sum() for y in yrs]
    rec = [c.loc[c.fiscal_year == y, "target"].sum() for y in yrs]
    fig, ax = plt.subplots(figsize=(8.5, 3.5))
    ax.bar(x - 0.2, tgt, width=0.4, color=GREY, label="Company target, extra zeros removed")
    ax.bar(x[2:] - 0.2, [a - b for a, b in zip(rec[2:], tgt[2:])], width=0.4, bottom=tgt[2:], facecolor="none",
           edgecolor=GREY, linestyle="--", label="As recorded")
    ax.bar(x + 0.2, list(actual.values()), width=0.4, color=[BLUE, BLUE, BLUE_L, BLUE_L],
           label="Actual (lighter = includes forecast)")
    for i, y in enumerate(yrs):
        ax.text(i + 0.2, actual[y] + 1e6, f"{actual[y] / tgt[i]:.0%}", ha="center", fontsize=8.5, color=INK2)
    ax.set_xticks(x, [f"FY{y}" for y in yrs]); ax.yaxis.set_major_formatter(USD_M)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left"); ax.grid(axis="x", visible=False); ax.set_ylim(0, 80e6)
    titled(ax, "Sales beat the company target every year",
           "Fiscal years run Jul-Jun; % = sales against target. FY2020 includes a June forecast, FY2021 is all forecast")
    save(fig, "a2b_target_vs_actual_fixed")

    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    ax.scatter(pts["stretch"], pts["attainment"], s=55, zorder=3, edgecolor="white",
               c=[GREEN if a >= 1 else BLUE if a >= .8 else ORANGE for a in pts["attainment"]])
    for _, q in pts.iterrows():
        dy = {"Garrett": -0.05, "David": 0.04, "Shu": 0.03}.get(q["Salesperson"].split()[0], 0)
        ax.text(q["stretch"] * 1.06, q["attainment"] + dy, q["Salesperson"].split()[0], fontsize=7.5, color=INK2, va="center")
    ax.set_xscale("log"); ax.set_xticks([0.5, 1, 2, 4, 8, 16], ["0.5x", "1x", "2x", "4x", "8x", "16x"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.axhline(1, color=INK2, linestyle="--", linewidth=1); ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("FY2020 quota as a multiple of the rep's FY2019 sales"); ax.set_ylabel("FY2020 sales against quota (Jul-May)")
    titled(ax, "The bigger the jump in quota, the lower the score", f"Sales reps, FY2020. Spearman rho {rho.statistic:.2f}")
    save(fig, "a3b_target_realism_fixed")
    (REPORTS / "target_check.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    main()
