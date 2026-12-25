"""One row per shipment, freight allocated back to lines by value, and a monthly series."""
import numpy as np
import pandas as pd

from config import INTERIM, LAST_FULL_MONTH, MATERIAL_LATE_DAYS, SERIES_START


def main():
    c = pd.read_pickle(INTERIM / "clean.pkl")
    li, sh = c["lines"].copy(), c["shipments"].copy()

    li = li.sort_values(["shipment_id", "line_value"], ascending=[True, False])
    g = li.groupby("shipment_id", sort=False)
    head = g.first()   # the highest-value line describes the shipment's product mix
    sh = sh.set_index("shipment_id")
    for col in ["country", "region", "fulfill_via", "inco_term", "mode", "vendor", "managed_by", "project_code"]:
        sh[col] = head[col]
    sh["main_product_group"] = head["product_group"]
    sh["main_sub_class"] = head["sub_class"]
    sh["main_item"] = head["item"]
    sh["items"] = g["item"].nunique()
    sh["packs"] = g["packs"].sum()
    sh["scheduled"] = g["scheduled"].min()
    sh["delivered"] = g["delivered"].max()
    sh["quote_sent"] = g["quote_sent"].min()
    sh["po_sent"] = g["po_sent"].min()
    sh["quote_sent_status"] = head["quote_sent_status"]
    sh["po_sent_status"] = head["po_sent_status"]
    sh["insurance"] = g["insurance"].sum(min_count=1)
    sh["first_line_share"] = g.apply(lambda d: d.loc[d["first_line"] == "Yes", "line_value"].sum()
                                     / max(d["line_value"].sum(), 1e-9), include_groups=False)
    sh["delay_days"] = (sh["delivered"] - sh["scheduled"]).dt.days
    sh["late"] = (sh["delay_days"] > 0).astype(int)
    sh["late_material"] = (sh["delay_days"] > MATERIAL_LATE_DAYS).astype(int)
    sh["on_exact_day"] = (sh["delay_days"] == 0).astype(int)
    sh["schedule_suspect"] = g["schedule_suspect"].max()
    sh["delay_band"] = pd.cut(sh["delay_days"], [-10_000, -90, -1, 0, 7, 30, 10_000],
                              labels=["90+ days early (suspect)", "Early", "On the day", "1-7 days late",
                                      "8-30 days late", "Over 30 days late"]).astype(str)
    sh["po_to_schedule_days"] = (sh["scheduled"] - sh["po_sent"]).dt.days
    sh["po_to_delivery_days"] = (sh["delivered"] - sh["po_sent"]).dt.days
    sh["quote_to_schedule_days"] = (sh["scheduled"] - sh["quote_sent"]).dt.days
    sh["year"] = sh["scheduled"].dt.year
    sh["scheduled_month"] = sh["scheduled"].dt.to_period("M").dt.to_timestamp()
    sh["delivered_month"] = sh["delivered"].dt.to_period("M").dt.to_timestamp()

    ok_val = sh["shipment_value"] > 0
    sh["freight_pct_value"] = np.where(ok_val & sh["freight"].notna(), sh["freight"] / sh["shipment_value"], np.nan)
    ok_w = sh["weight_plausible"] == "OK"
    sh["freight_per_kg"] = np.where(ok_w & sh["freight"].notna(), sh["freight"] / sh["weight_kg"], np.nan)
    sh["value_per_kg"] = np.where(ok_w & ok_val, sh["shipment_value"] / sh["weight_kg"], np.nan)
    sh = sh.reset_index()

    # split freight, weight and insurance across lines by value (evenly if value is 0)
    li = li.merge(sh[["shipment_id", "freight", "weight_kg", "shipment_value", "lines", "freight_status",
                      "weight_plausible"]], on="shipment_id")
    share = np.where(li["shipment_value"] > 0, li["line_value"] / li["shipment_value"].where(li["shipment_value"] > 0),
                     1 / li["lines"])
    li["value_share_in_shipment"] = share
    li["freight_alloc"] = li["freight"] * share
    li["weight_alloc_kg"] = np.where(li["weight_plausible"] == "OK", li["weight_kg"] * share, np.nan)
    li["late"] = (li["delay_days"] > 0).astype(int)
    li["late_material"] = (li["delay_days"] > MATERIAL_LATE_DAYS).astype(int)
    assert np.isclose(li["freight_alloc"].sum(), sh["freight"].sum())

    # monthly delivered series (complete months only)
    m = sh[(sh["delivered_month"] >= SERIES_START) & (sh["delivered_month"] <= LAST_FULL_MONTH)]
    monthly = (m.groupby("delivered_month")
               .agg(shipments=("shipment_id", "size"), value=("shipment_value", "sum"), lines=("lines", "sum"),
                    late=("late", "sum"),
                    freight_recorded=("freight", "sum"),
                    value_freight_recorded=("shipment_value", lambda v: v[m.loc[v.index, "freight"].notna()].sum()))
               .asfreq("MS", fill_value=0).reset_index().rename(columns={"delivered_month": "month_start"}))
    print(sh[["late", "late_material", "on_exact_day"]].mean().round(3).to_dict())
    print(sh.groupby("fulfill_via")[["late", "on_exact_day"]].mean().round(3))
    print(monthly.tail(3).to_string(index=False), len(monthly))
    pd.to_pickle({"lines": li, "shipments": sh, "monthly": monthly}, INTERIM / "features.pkl")


if __name__ == "__main__":
    main()
