"""Write the tables that Power BI loads."""
import numpy as np
import pandas as pd

from config import INTERIM, PROCESSED, REGION_TEAM

BAND_SORT = {"90+ days early (suspect)": 1, "Early": 2, "On the day": 3, "1-7 days late": 4, "8-30 days late": 5,
             "Over 30 days late": 6}
TIER_SORT = {"High": 1, "Medium": 2, "Low": 3}
FREIGHT_SORT = {"Lean (under 5% of value)": 1, "Typical (5-20%)": 2, "Expensive (over 20%)": 3,
                "No value to compare": 4, "Freight not in file": 5}


def d(s):
    return pd.to_datetime(s).dt.date


def main():
    L = pd.read_pickle(INTERIM / "labelled.pkl")
    sh, li, mo, vs, cs = L["shipments"], L["lines"], L["monthly"], L["vendors"], L["countries"]
    kg = pd.read_pickle(INTERIM / "clean.pkl")["kg_per_pack"]

    prod = (li.groupby("item").agg(product_group=("product_group", "first"), sub_class=("sub_class", "first"),
                                   molecule=("molecule", "first"), brand=("brand", "first"), dosage=("dosage", "first"),
                                   dosage_form=("dosage_form", "first"), units_per_pack=("units_per_pack", "first"),
                                   median_pack_price=("pack_price", "median"))
            .reset_index().sort_values("item").reset_index(drop=True))
    prod.insert(0, "product_key", np.arange(1, len(prod) + 1))
    prod["kg_per_pack"] = prod["item"].map(kg).round(4)
    pkey = prod.set_index("item")["product_key"]

    fs = sh[["shipment_id", "country", "vendor", "fulfill_via", "inco_term", "mode", "managed_by", "project_code",
             "main_product_group", "main_sub_class", "lines", "items", "packs", "shipment_value", "freight",
             "freight_status", "weight_kg", "weight_plausible", "insurance", "freight_pct_value", "freight_per_kg",
             "freight_tier", "scheduled", "delivered", "quote_sent", "po_sent", "delay_days", "delay_band", "late",
             "late_material", "on_exact_day", "schedule_suspect", "po_to_schedule_days", "po_to_delivery_days",
             "quote_to_schedule_days", "late_risk_score", "risk_tier", "score_source"]].copy()
    for c in ["scheduled", "delivered", "quote_sent", "po_sent"]:
        fs[c] = d(fs[c])
    fs["delay_band_sort"] = fs["delay_band"].map(BAND_SORT)
    fs["risk_tier_sort"] = fs["risk_tier"].map(TIER_SORT)
    fs["freight_tier_sort"] = fs["freight_tier"].map(FREIGHT_SORT)
    for c in ["freight_pct_value", "freight_per_kg", "late_risk_score"]:
        fs[c] = fs[c].round(5)

    fl = li[["line_id", "shipment_id", "order_id", "quote_id", "project_code", "item", "scheduled", "delivered",
             "delay_days", "late", "late_material", "packs", "line_value", "pack_price", "unit_price", "insurance",
             "freight_alloc", "weight_alloc_kg", "value_share_in_shipment", "first_line", "manufacturing_site",
             "quote_sent_status", "po_sent_status", "freight_raw_status", "zero_value"]].copy()
    fl.insert(2, "product_key", fl.pop("item").map(pkey))
    for c in ["scheduled", "delivered"]:
        fl[c] = d(fl[c])
    for c in ["freight_alloc", "weight_alloc_kg", "value_share_in_shipment"]:
        fl[c] = fl[c].round(4)
    fl = fl.sort_values("line_id")

    dc = cs.rename(columns={"shipments": "scored_shipments"}).copy()
    for c in ["late_rate", "expected_rate", "ci_low", "ci_high", "share_from_rdc"]:
        dc[c] = dc[c].round(4)
    dc["expected_late"] = dc["expected_late"].round(2)
    dc["value"] = dc["value"].round(2)
    dc["scorecard_sort"] = dc["scorecard"].map({"Later than its mix predicts": 1, "In line with its mix": 2,
                                                "Better than its mix predicts": 3, "Too few shipments": 4})
    team = pd.DataFrame({"region": list(REGION_TEAM), "UPN": list(REGION_TEAM.values())})

    dv = (sh.groupby("vendor").agg(shipments=("shipment_id", "size"), value=("shipment_value", "sum"),
                                   main_route=("fulfill_via", lambda s: s.mode().iloc[0]))
          .reset_index().merge(vs[["vendor", "late_rate", "ci_low", "ci_high", "on_exact_day", "scorecard"]],
                               on="vendor", how="left"))
    dv["scorecard"] = np.where(dv["vendor"] == "SCMS from RDC", "Regional warehouse (not scored)",
                               dv["scorecard"].fillna("Too few direct shipments"))
    dv["scorecard_sort"] = dv["scorecard"].map({"Worse than average": 1, "In line": 2, "Better than average": 3,
                                                "Too few direct shipments": 4, "Regional warehouse (not scored)": 5})

    fm = mo.copy()
    for c in ["value", "freight_recorded", "value_freight_recorded"]:
        fm[c] = fm[c].round(2)
    fm["month_start"] = d(fm["month_start"])
    out = {"fact_shipment": fs, "fact_line": fl, "dim_country": dc, "dim_region_team": team, "dim_vendor": dv,
           "dim_product": prod, "fact_monthly": fm}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<18} {len(df):>7,} rows")
    assert fs["shipment_id"].is_unique and fl["line_id"].is_unique and fl["product_key"].notna().all()
    assert set(fl["shipment_id"]) <= set(fs["shipment_id"]) and set(fs["country"]) <= set(dc["country"])
    assert set(fs["vendor"]) <= set(dv["vendor"]) and set(dc["region"]) <= set(team["region"])
    assert fs[["delay_band_sort", "risk_tier_sort", "freight_tier_sort"]].notna().all().all()
    assert dv["scorecard_sort"].notna().all() and dc["scorecard_sort"].notna().all()
    assert np.isclose(fl["freight_alloc"].sum(), fs["freight"].sum(), rtol=1e-6)


if __name__ == "__main__":
    main()
