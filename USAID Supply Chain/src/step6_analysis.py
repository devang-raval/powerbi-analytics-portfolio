"""Charts and statistics behind reports/analysis_findings.md."""
import json
import textwrap

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MultipleLocator, PercentFormatter

from config import CHARTS, INTERIM, LAST_FULL_MONTH, MATERIAL_LATE_DAYS, PROCESSED, ROOT

BLUE, BLUE_L, GREY, INK, INK2, SURFACE, ORANGE, GREEN = ("#2a78d6", "#8fb8ea", "#a3a29c", "#0b0b0b", "#52514e",
                                                          "#fcfcfb", "#eb6834", "#1baf7a")
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "font.family": "DejaVu Sans",
    "font.size": 10, "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe7",
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left", "text.parse_math": False})
PCT = PercentFormatter(1, decimals=0)
MODES = ["Air", "Air Charter", "Truck", "Ocean"]


def titled(ax, title, sub, width=118):
    sub = textwrap.fill(sub, width)
    ax.set_title(title, pad=22 + 11 * sub.count("\n"))
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2, va="bottom")


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def r4(x):
    return None if pd.isna(x) else round(float(x), 4)


def main():
    L = pd.read_pickle(INTERIM / "labelled.pkl")
    sh, li, mo, vs, cs = L["shipments"], L["lines"], L["monthly"], L["vendors"], L["countries"]
    ok = sh[sh["schedule_suspect"] == 0]
    S = {"headline": {"lines": int(len(li)), "shipments": int(len(sh)), "countries": int(sh["country"].nunique()),
                      "vendors": int(li["vendor"].nunique()), "products": int(li["item"].nunique()),
                      "commodity_value": r4(li["line_value"].sum()),
                      "freight_recorded": r4(sh["freight"].sum()),
                      "first_scheduled": str(sh["scheduled"].min().date()),
                      "last_delivered": str(sh["delivered"].max().date()),
                      "share_from_rdc_shipments": r4((sh["fulfill_via"] == "From RDC").mean()),
                      "share_arv_value": r4(li.loc[li["product_group"] == "ARV", "line_value"].sum()
                                            / li["line_value"].sum()),
                      "late_rate": r4(ok["late"].mean()), "late_material_rate": r4(ok["late_material"].mean()),
                      "suspect_schedules": int(sh["schedule_suspect"].sum())}}

    # late rate by year and route
    yr = ok.groupby(["year", "fulfill_via"])["late"].agg(["mean", "size"]).reset_index()
    yr = yr[yr["year"] >= 2007]
    piv = yr.pivot(index="year", columns="fulfill_via", values="mean")
    S["late_rate_by_year"] = {r: piv[r].round(4).to_dict() for r in piv.columns}
    S["late_rate_by_route"] = ok.groupby("fulfill_via")["late"].mean().round(4).to_dict()
    S["late_material_by_route"] = ok.groupby("fulfill_via")["late_material"].mean().round(4).to_dict()
    rdc = ok[ok["fulfill_via"] == "From RDC"]
    rm = rdc.groupby("scheduled_month")["late"].mean()
    S["rdc_monthly_late_autocorr"] = r4(rm.autocorr(1))
    early_rdc = rdc[rdc["year"].between(2007, 2009)]["late"].mean()
    late_rdc = rdc[rdc["year"].between(2013, 2015)]["late"].mean()
    S["rdc_late_2007_09"], S["rdc_late_2013_15"] = r4(early_rdc), r4(late_rdc)
    S["rdc_late_when_late_median_days"] = r4(rdc.loc[rdc["late"] == 1, "delay_days"].median())
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    for route, col in [("From RDC", ORANGE), ("Direct Drop", BLUE)]:
        s = piv[route]
        ax.plot(s.index, s.values, color=col, linewidth=2, marker="o", markersize=4)
        ax.text(s.index[-1] + 0.15, s.values[-1], "Regional warehouse" if route == "From RDC" else "Direct from vendor",
                color=INK, fontsize=9, va="center")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlim(2006.6, 2016.6)
    ax.set_ylabel("Shipments delivered after schedule")
    ax.grid(axis="x", visible=False)
    titled(ax, f"Warehouse shipments went from {early_rdc:.0%} late (2007-09) to {late_rdc:.0%} (2013-15)",
           f"Share of shipments delivered after the scheduled date, by year scheduled. Month-to-month the warehouse "
           f"late rate carries over strongly (autocorrelation {rm.autocorr(1):.2f}): lateness comes in waves")
    save(fig, "a1_late_by_year_route")

    # delay distribution by route: the exact-day spike
    bands = ["90+ days early (suspect)", "Early", "On the day", "1-7 days late", "8-30 days late", "Over 30 days late"]
    dist = (sh.groupby("fulfill_via")["delay_band"].value_counts(normalize=True).unstack(0).reindex(bands).fillna(0))
    S["delay_band_share"] = {r: dist[r].round(4).to_dict() for r in dist.columns}
    exact_dd = dist.loc["On the day", "Direct Drop"]
    exact_rdc = dist.loc["On the day", "From RDC"]
    S["exact_day_direct"], S["exact_day_rdc"] = r4(exact_dd), r4(exact_rdc)
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    x = np.arange(len(bands))
    w = 0.38
    ax.bar(x - w / 2 - 0.01, dist["Direct Drop"], w, color=BLUE, label="Direct from vendor")
    ax.bar(x + w / 2 + 0.01, dist["From RDC"], w, color=ORANGE, label="Regional warehouse")
    for i, b in enumerate(bands):
        for off, r in [(-w / 2, "Direct Drop"), (w / 2, "From RDC")]:
            v = dist.loc[b, r]
            ax.text(i + off, v + 0.012, f"{v:.0%}", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(x, [b.replace(" (suspect)", "\n(suspect)") for b in bands], fontsize=8.5)
    ax.yaxis.set_major_formatter(PCT)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.grid(axis="x", visible=False)
    titled(ax, f"{exact_dd:.0%} of direct shipments arrive on the exact scheduled day: too neat to be real",
           f"Delivered vs scheduled date, share of shipments by route (warehouse: {exact_rdc:.0%} on the day). "
           "Direct-drop schedules look back-filled, so their on-time rate is an upper bound")
    save(fig, "a2_delay_distribution")

    # air premium: raw per-kg vs like-for-like
    k = sh[sh["freight_per_kg"].notna() & sh["mode"].isin(MODES)].copy()
    raw = k.groupby("mode")["freight_per_kg"].median()
    k["lf"], k["lw"] = np.log(k["freight"]), np.log(k["weight_kg"])
    fit = smf.ols('lf ~ lw + C(mode, Treatment("Ocean")) + C(year) + C(region)', k).fit()
    adj = {m: float(np.exp(fit.params.get(f'C(mode, Treatment("Ocean"))[T.{m}]', 0.0))) for m in MODES}
    S["freight_per_kg_median"] = raw.round(3).to_dict()
    S["freight_pct_value_median_by_mode"] = (sh[sh["freight_pct_value"].notna() & sh["mode"].isin(MODES)]
                                             .groupby("mode")["freight_pct_value"].median().round(4).to_dict())
    S["median_weight_by_mode"] = k.groupby("mode")["weight_kg"].median().round(0).to_dict()
    S["freight_model"] = {"weight_elasticity": r4(fit.params["lw"]), "r2": r4(fit.rsquared), "n": int(fit.nobs),
                          "doubling_weight_raises_freight_by": r4(2 ** fit.params["lw"] - 1),
                          "like_for_like_multiplier_vs_ocean": {m: r4(v) for m, v in adj.items()},
                          "raw_multiplier_vs_ocean": {m: r4(raw[m] / raw["Ocean"]) for m in MODES}}
    dd_lead = sh[sh["fulfill_via"] == "Direct Drop"].groupby("mode")["po_to_delivery_days"].median()
    S["direct_po_to_delivery_median_days"] = dd_lead.round(0).to_dict()
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    order = ["Air Charter", "Air", "Truck"]
    y = np.arange(len(order))
    rv = [raw[m] / raw["Ocean"] for m in order]
    av = [adj[m] for m in order]
    ax.barh(y + 0.2, rv, 0.36, color=BLUE_L, label="Raw: median $ per kg")
    ax.barh(y - 0.2, av, 0.36, color=BLUE, label="Like-for-like: same weight, year and region")
    for i in range(len(order)):
        ax.text(rv[i] + 0.06, y[i] + 0.2, f"{rv[i]:.1f}x", va="center", fontsize=8.5, color=INK2)
        ax.text(av[i] + 0.06, y[i] - 0.2, f"{av[i]:.2f}x", va="center", fontsize=8.5, color=INK)
    ax.axvline(1, color=INK2, linewidth=1, linestyle="--")
    ax.text(1.03, -0.62, "Ocean = 1x", fontsize=8, color=INK2)
    ax.set_yticks(y, order)
    ax.set_xlabel("Freight cost relative to ocean")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    ax.grid(axis="y", visible=False)
    titled(ax, f"Air looks {raw['Air'] / raw['Ocean']:.0f}x dearer than ocean per kg; like-for-like it's "
               f"{adj['Air']:.2f}x",
           f"Most of the raw gap is size: air shipments are small (median {k[k['mode'] == 'Air']['weight_kg'].median():,.0f} kg vs "
           f"{k[k['mode'] == 'Ocean']['weight_kg'].median():,.0f} kg by sea), and freight per kg falls steeply with weight")
    save(fig, "a3_air_premium")

    # economies of scale
    el = fit.params["lw"]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    for m, col in [("Air", BLUE), ("Truck", ORANGE), ("Ocean", GREEN), ("Air Charter", GREY)]:
        d = k[k["mode"] == m]
        ax.scatter(d["weight_kg"], d["freight"], s=8, alpha=0.35, color=col, linewidths=0, label=m)
    xs = np.logspace(0, 5.5, 50)
    mid = np.exp(fit.params["Intercept"] + fit.params['C(mode, Treatment("Ocean"))[T.Air]']
                 + np.mean([fit.params.get(p, 0) for p in fit.params.index if p.startswith("C(year")]))
    ax.plot(xs, mid * xs ** el, color=INK, linewidth=1.5)
    ax.text(xs[-12], mid * xs[-12] ** el * 1.8, f"slope {el:.2f}", fontsize=8.5, color=INK)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.set_xlabel("Shipment weight (kg, log scale)")
    ax.set_ylabel("Freight cost (log scale)")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", markerscale=2)
    titled(ax, f"Doubling a shipment's weight raises its freight by only {2 ** el - 1:.0%}",
           f"{len(k):,} shipments with recorded freight and a plausible weight. Line = fitted air shipments "
           f"(regression on weight, mode, year, region; R² {fit.rsquared:.2f}). Consolidating is the cheapest lever")
    save(fig, "a4_freight_scale")

    # freight data recovery
    val = li["line_value"].sum()
    rawshare = li.groupby("freight_raw_status")["line_value"].sum() / val
    after = li.groupby("freight_status")["line_value"].sum() / val
    S["freight_value_share_raw"] = rawshare.round(4).to_dict()
    S["freight_value_share_resolved"] = after.round(4).to_dict()
    S["freight_lines_raw_numeric"] = int((li["freight_raw_status"] == "Recorded").sum())
    S["freight_lines_resolved"] = int(li["freight"].notna().sum())
    S["freight_shipments_status"] = sh["freight_status"].value_counts().to_dict()
    S["weight_plausibility"] = sh["weight_plausible"].value_counts().to_dict()
    segs = [("Recorded", "Freight on the line", BLUE), ("On another line of the shipment", "'See DN-…' reference",
                                                         BLUE_L),
            ("Included in commodity cost", "Included in price", GREY), ("Invoiced separately", "Invoiced separately",
                                                                          ORANGE)]
    fig, ax = plt.subplots(figsize=(8.5, 2.6))
    for row, (lab, sh_) in enumerate([("Raw column", rawshare), ("After resolving references", after)]):
        left = 0
        for key, name, col in segs:
            v = float(sh_.get(key, 0))
            if v <= 0:
                continue
            ax.barh(row, v - 0.002, left=left, color=col, height=0.55, label=name if row == 0 else None)
            if v > 0.04:
                ax.text(left + v / 2, row, f"{v:.0%}", ha="center", va="center", fontsize=9,
                        color="white" if col in (BLUE, ORANGE) else INK)
            left += v
    ax.set_yticks([0, 1], ["Raw column", "After resolving\nreferences"])
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlim(0, 1)
    ax.grid(visible=False)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    titled(ax, f"{rawshare.get('On another line of the shipment', 0):.0%} of commodity value had its freight hidden "
               "behind a 'See …' reference",
           f"Share of commodity value by what the freight column says. Resolved, freight is known for "
           f"{after.get('Recorded', 0):.0%} of value")
    save(fig, "a5_freight_recovery")

    # forecast
    fc = pd.read_csv(PROCESSED / "fact_forecast.csv", parse_dates=["month_start"])
    sc = pd.read_csv(PROCESSED / "forecast_scores.csv")
    tot = pd.read_csv(PROCESSED / "forecast_totals.csv")
    S["forecast_scores"] = sc.round(4).to_dict("records")
    S["forecast_totals"] = tot.round(2).to_dict("records")
    t_s = tot[tot["series"] == "Shipments delivered"].iloc[0]
    sel = sc[(sc["series"] == "Shipments delivered") & sc["selected"]].iloc[0]
    hist = mo[mo["month_start"] >= "2011-01-01"]
    f_s = fc[fc["series"] == "Shipments delivered"]
    fig, ax = plt.subplots(figsize=(8.5, 3.5))
    ax.bar(hist["month_start"], hist["shipments"], width=22, color=BLUE_L)
    ax.plot(f_s["month_start"], f_s["forecast"], color=ORANGE, linewidth=2, marker="o", markersize=3,
            label=f"Forecast ({sel['model']})")
    ax.fill_between(f_s["month_start"], f_s["low"], f_s["high"], color=ORANGE, alpha=0.15, linewidth=0,
                    label="80% range")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Shipments delivered")
    titled(ax, f"About {t_s['forecast_total']:,.0f} shipments expected Sep 2015 - Aug 2016 "
               f"(80% range {t_s['low']:,.0f}-{t_s['high']:,.0f})",
           f"Monthly deliveries since 2011 and the 12-month forecast. Backtest error (WAPE) {sel['wape']:.0%} a month, "
           f"bias {sel['bias_pct']:+.1%}; last 12 months: {t_s['last_12m_actual']:,.0f}")
    save(fig, "a6_forecast")

    # late-risk model
    ms = pd.read_csv(PROCESSED / "late_model_scores.csv")
    gc = pd.read_csv(PROCESSED / "late_gains_curve.csv")
    tv = pd.read_csv(PROCESSED / "risk_tier_validation.csv")
    imp = pd.read_csv(PROCESSED / "late_feature_importance.csv")
    S["late_model_scores"] = ms.round(4).to_dict("records")
    S["risk_tier_validation"] = tv.round(4).to_dict("records")
    S["late_feature_importance_top5"] = imp.head(5).round(4).to_dict("records")
    best = ms[ms["selected"]]["model"].iloc[0]
    b_all = ms[(ms["model"] == best) & ms["test_set"].str.startswith("All")].iloc[0]
    b_rdc = ms[(ms["model"] == best) & ms["test_set"].str.startswith("Warehouse")].iloc[0]
    base_all = ms[ms["model"].str.contains("baseline") & ms["test_set"].str.startswith("All")].iloc[0]
    g = gc[gc["model"] == best]
    at20 = float(np.interp(0.2, g["share_reviewed"], g["share_of_late_caught"]))
    S["late_model_caught_top20"] = r4(at20)
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    for m, col, lw in [(best, BLUE, 2.2), ("Route x mode rate (baseline)", GREY, 1.6)]:
        d = gc[gc["model"] == m]
        ax.plot(d["share_reviewed"], d["share_of_late_caught"], color=col, linewidth=lw,
                label=f"{m} (AUC {ms[(ms['model'] == m) & ms['test_set'].str.startswith('All')]['auc'].iloc[0]:.3f})")
    ax.plot([0, 1], [0, 1], color=GREY, linewidth=1, linestyle=":")
    ax.scatter([0.2], [at20], color=BLUE, zorder=3, s=30)
    ax.text(0.22, at20 - 0.05, f"top 20% of scores hold {at20:.0%} of late shipments", fontsize=8.5, color=INK)
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Shipments reviewed, highest risk first (2014-15, out-of-time)")
    ax.set_ylabel("Late shipments caught")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    titled(ax, f"The risk score sorts routes, not shipments: AUC {b_all['auc']:.2f} overall, "
               f"{b_rdc['auc']:.2f} inside the warehouse flow",
           f"Trained on 2007-13, tested on 2014-15. The baseline (route x mode late rate) reaches AUC "
           f"{base_all['auc']:.3f} against the model's {b_all['auc']:.3f}: booking details add little once you know the "
           "route, and inside the warehouse flow the model is close to a coin toss")
    save(fig, "a7_risk_gains")

    # vendor scorecard
    S["vendor_scorecard"] = vs[["vendor", "shipments", "late_rate", "ci_low", "ci_high", "on_exact_day",
                                "scorecard"]].round(4).to_dict("records")
    S["direct_drop_avg_late"] = r4(vs["direct_drop_avg"].iloc[0])
    top = vs.head(12).iloc[::-1]
    short = top["vendor"].str.replace(r"\s*\(.*\)", "", regex=True).str.title().str.slice(0, 32)
    worse = vs[vs["scorecard"] == "Worse than average"]
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    yy = np.arange(len(top))
    cols = [ORANGE if s_ == "Worse than average" else (GREEN if s_ == "Better than average" else GREY)
            for s_ in top["scorecard"]]
    ax.hlines(yy, top["ci_low"], top["ci_high"], color=cols, linewidth=2)
    ax.scatter(top["late_rate"], yy, color=cols, s=36, zorder=3)
    ax.axvline(vs["direct_drop_avg"].iloc[0], color=INK2, linestyle="--", linewidth=1)
    ax.text(vs["direct_drop_avg"].iloc[0] + 0.003, -0.9, f"direct-drop average {vs['direct_drop_avg'].iloc[0]:.1%}",
            fontsize=8, color=INK2)
    ax.set_ylim(-1.3, len(top) - 0.4)
    ax.xaxis.set_major_locator(MultipleLocator(0.05))
    ax.set_yticks(yy, [f"{n} ({s_:,})" for n, s_ in zip(short, top["shipments"])], fontsize=8.5)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Late rate with 95% interval (shipments in brackets)")
    ax.grid(axis="y", visible=False)
    titled(ax, f"{len(worse)} vendors run later than average, led by {worse.iloc[0]['vendor'].split(',')[0].split(' ')[0].title()} "
               f"and {worse.iloc[1]['vendor'].split(',')[0].split(' ')[0].title()}",
           "The 12 biggest direct-drop vendors. Orange = the whole interval sits above the average, green = below. "
           f"Caution: the 'better' vendors also land on the exact scheduled day "
           f"{vs.loc[vs['scorecard'] == 'Better than average', 'on_exact_day'].min():.0%}+ of the time (DQ-20)")
    save(fig, "a8_vendor_scorecard")

    # countries vs their mix
    big = cs[cs["shipments"] >= 100].copy()
    S["country_scorecard"] = cs[cs["shipments"] >= 30][["country", "region", "shipments", "late_rate",
                                                         "expected_rate", "ci_low", "ci_high", "share_from_rdc",
                                                         "scorecard"]].round(4).to_dict("records")
    big = big.sort_values("late_rate")
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    yy = np.arange(len(big))
    cols = [ORANGE if s_.startswith("Later") else (GREEN if s_.startswith("Better") else GREY) for s_ in big["scorecard"]]
    ax.hlines(yy, big["ci_low"], big["ci_high"], color=cols, linewidth=2)
    ax.scatter(big["late_rate"], yy, color=cols, s=36, zorder=3, label="Actual late rate (95% interval)")
    ax.scatter(big["expected_rate"], yy, marker="|", color=INK, s=140, zorder=4, linewidths=2,
               label="Expected from its route and mode mix")
    ax.set_yticks(yy, [f"{c} ({n:,})" for c, n in zip(big["country"], big["shipments"])], fontsize=8.5)
    ax.xaxis.set_major_formatter(PCT)
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Line2D([], [], marker="o", color=GREY, linestyle="-", label="Actual late rate (95% interval)"),
                       Line2D([], [], marker="|", color=INK, linestyle="", markersize=10, markeredgewidth=2,
                              label="Expected from its route and mode mix")],
              frameon=False, fontsize=8, loc="lower right")
    ax.xaxis.set_major_locator(MultipleLocator(0.05))
    late_c = big[big["scorecard"].str.startswith("Later")].sort_values("shipments", ascending=False)
    worst2 = late_c.sort_values("late_rate", ascending=False).head(2)
    S["countries_later_than_mix"] = late_c["country"].tolist()
    ratio = worst2["late_rate"] / worst2["expected_rate"]
    nm = [c.replace("Congo, DRC", "DR Congo") for c in worst2["country"]]
    biggest = big.loc[big["shipments"].idxmax()]
    extra = (f" {biggest['country']}, the biggest market by shipments, is also later than its mix "
             f"({biggest['late_rate']:.0%} vs {biggest['expected_rate']:.0%})."
             if biggest["scorecard"].startswith("Later") else "")
    titled(ax, f"{nm[0]} and {nm[1]} run late {ratio.min():.1f}-{ratio.max():.1f}x as often as their shipping mix "
               "predicts",
           "Countries with 100+ shipments. Expected = the late rate its mix of routes and modes would give anywhere. "
           + "; ".join(f"{n}: {r.late_rate:.0%} actual vs {r.expected_rate:.0%} expected"
                       for n, r in zip(nm, worst2.itertuples())) + "." + extra)
    save(fig, "a9_country_vs_mix")

    # supporting numbers
    S["late_rate_by_mode"] = ok.groupby("mode")["late"].mean().round(4).to_dict()
    S["material_late_days"] = MATERIAL_LATE_DAYS
    S["forecast_last_full_month"] = str(LAST_FULL_MONTH.date())
    S["value_by_mode_share"] = (sh.groupby("mode")["shipment_value"].sum() / sh["shipment_value"].sum()).round(4).to_dict()
    (ROOT / "reports" / "analysis_stats.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k_: S[k_] for k_ in ["headline", "late_rate_by_route", "freight_model", "exact_day_direct",
                                            "rdc_late_2007_09", "rdc_late_2013_15", "late_model_caught_top20"]},
                     indent=1, default=str))


if __name__ == "__main__":
    main()
