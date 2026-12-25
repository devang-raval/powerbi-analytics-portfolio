"""Clean the shipment lines and build the shipment table.

Freight and weight are recorded once per shipment; the other lines say "See DN-304 (ID#:10589)".
Those references are resolved here.
"""
import numpy as np
import pandas as pd

from config import DATE_LONG, DATE_US, INTERIM, PROCESSED, REGIONS, SUSPECT_EARLY_DAYS

LOG = []


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def main():
    df = pd.read_pickle(INTERIM / "raw.pkl").copy()
    n = len(df)
    log("File encoding and line endings", n,
        "UTF-8 with a byte-order mark and CR-only (old Mac) line endings. Read with the BOM stripped and CR as the "
        "row separator; the Power Query in this project does the same", "Medium")

    df = df.rename(columns={"ID": "line_id", "ASN/DN #": "shipment_id", "PO / SO #": "order_id", "PQ #": "quote_id",
                            "Project Code": "project_code", "Fulfill Via": "fulfill_via",
                            "Vendor INCO Term": "inco_term", "Shipment Mode": "mode", "Product Group": "product_group",
                            "Sub Classification": "sub_class", "Item Description": "item", "Molecule/Test Type":
                            "molecule", "Dosage Form": "dosage_form", "Unit of Measure (Per Pack)": "units_per_pack",
                            "Line Item Quantity": "packs", "Line Item Value": "line_value", "Pack Price": "pack_price",
                            "Unit Price": "unit_price", "Manufacturing Site": "manufacturing_site",
                            "First Line Designation": "first_line", "Managed By": "managed_by"})
    df["line_id"] = df["line_id"].astype(int)
    for c in ["units_per_pack", "packs"]:
        df[c] = df[c].astype(int)
    for c in ["line_value", "pack_price", "unit_price"]:
        df[c] = df[c].astype(float)

    # dates: two formats plus text placeholders
    for c, new in [("Scheduled Delivery Date", "scheduled"), ("Delivered to Client Date", "delivered"),
                   ("Delivery Recorded Date", "recorded")]:
        df[new] = pd.to_datetime(df[c], format=DATE_LONG)
    log("Delivery dates as '2-Jun-06' text", 3 * n, "Parsed with an explicit day-month-year format; none failed")
    for c, new, ph in [("PQ First Sent to Client Date", "quote_sent", {"Pre-PQ Process": "Before quotes were used",
                                                                       "Date Not Captured": "Not captured"}),
                       ("PO Sent to Vendor Date", "po_sent", {"N/A - From RDC": "Not applicable (from warehouse)",
                                                              "Date Not Captured": "Not captured"})]:
        df[new] = pd.to_datetime(df[c], format=DATE_US, errors="coerce")
        df[f"{new}_status"] = df[c].map(ph).fillna("Captured")
        bad = df[new].isna() & (df[f"{new}_status"] == "Captured")
        if bad.any():
            raise ValueError(f"{c}: {bad.sum()} unparsed dates")
        log(f"'{c}' mixes US dates with text", (df[new].isna()).sum(),
            f"Dates are '9/11/14' (month/day/year), a different format from the delivery dates. Text placeholders "
            f"({', '.join(repr(k) for k in ph)}) become blank dates with a status column, so they never get read "
            "as a date or as zero", "Medium")
    pre = (df["quote_sent_status"] == "Before quotes were used")
    log("Quotes didn't exist before 2009", pre.sum(),
        f"'Pre-PQ Process' lines are all scheduled by {df.loc[pre, 'scheduled'].max():%b %Y}; quoted lines start in "
        f"{df.loc[~pre, 'scheduled'].min():%b %Y}. A process change, not missing data. Kept, flagged by the status")

    # freight and weight: resolve the 'See ...' references
    raw_f, raw_w = df["Freight Cost (USD)"], df["Weight (Kilograms)"]
    df["freight_num"] = pd.to_numeric(raw_f, errors="coerce")
    df["weight_num"] = pd.to_numeric(raw_w, errors="coerce")
    ref = raw_f.str.extract(r"See (\S+) \(ID#:(\d+)\)")
    wref = raw_w.str.extract(r"See (\S+) \(ID#:(\d+)\)")
    has_ref = ref[1].notna()
    tgt = df.set_index("line_id")["shipment_id"]
    same = (ref.loc[has_ref, 1].astype(int).map(tgt).values == df.loc[has_ref, "shipment_id"].values).mean()
    same_w = (wref[1].dropna().astype(int).values == ref.loc[wref[1].notna(), 1].astype(int).values).mean()
    per_ship = df.groupby("shipment_id")["freight_num"].count()
    log("Freight and weight as 'See DN-304 (ID#:10589)'", has_ref.sum(),
        f"Every reference points to a line in the same shipment ({same:.0%}), and weight references point to the "
        f"same line as freight ({same_w:.0%}). So freight and weight are shipment-level numbers stored on one 'anchor' "
        f"line. No shipment has more than {per_ship.max()} numeric freight value. Resolved to the shipment; summing "
        f"the raw column would count nothing for {has_ref.sum():,} lines, and copying the value to each line would double count",
        "High")

    def status(raw, num, kind):
        s = pd.Series("Recorded", index=raw.index)
        s[raw.str.startswith("See ")] = "On another line of the shipment"
        if kind == "freight":
            s[raw == "Freight Included in Commodity Cost"] = "Included in commodity cost"
            s[raw == "Invoiced Separately"] = "Invoiced separately"
        else:
            s[raw == "Weight Captured Separately"] = "Captured separately"
        if (s.eq("Recorded") & num.isna()).any():
            raise ValueError(f"unexpected {kind} text")
        return s

    df["freight_raw_status"] = status(raw_f, df["freight_num"], "freight")
    df["weight_raw_status"] = status(raw_w, df["weight_num"], "weight")
    inc = df["freight_raw_status"] == "Included in commodity cost"
    log("Freight 'Included in Commodity Cost'", inc.sum(),
        f"Not zero: the vendor delivered and folded freight into the price ({(df.loc[inc, 'inco_term'] == 'DDP').mean():.0%} "
        "are DDP terms). Freight left blank, status kept, and these shipments are excluded from freight-rate "
        "analysis. Treating the text as 0 would make DDP look free", "High")
    log("Freight 'Invoiced Separately'", (df["freight_raw_status"] == "Invoiced separately").sum(),
        "Freight exists but isn't in this file. Left blank with its status")
    log("Weight 'Captured Separately'", (df["weight_raw_status"] == "Captured separately").sum(),
        "Weight not in this file. Left blank with its status")
    z = (df["weight_num"] == 0).sum()
    df.loc[df["weight_num"] == 0, "weight_num"] = np.nan
    log("Zero weight", z, "Set to blank: a shipment with freight can't weigh 0 kg")

    # ship-level frame (one anchor value per shipment)
    first = lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan
    sh = df.groupby("shipment_id").agg(
        freight=("freight_num", first), weight_kg=("weight_num", first), lines=("line_id", "size"),
        shipment_value=("line_value", "sum"),
        freight_status=("freight_raw_status", lambda s: next((x for x in ["Recorded", "Included in commodity cost",
                                                                         "Invoiced separately"] if (s == x).any()),
                                                            "Unknown")),
        weight_status=("weight_raw_status", lambda s: "Recorded" if (s == "Recorded").any() else
                       ("Captured separately" if (s == "Captured separately").any() else "Unknown")))
    # a 'See ...' line whose anchor says 'Invoiced separately' inherits that status
    sh.loc[sh["freight"].isna() & (sh["freight_status"] == "Recorded"), "freight_status"] = "Invoiced separately"
    sh.loc[sh["weight_kg"].isna() & (sh["weight_status"] == "Recorded"), "weight_status"] = "Captured separately"

    # implausible weights, compared with the median kg per pack
    single = sh.index[sh["lines"] == 1]
    sl = df[df["shipment_id"].isin(single) & df["weight_num"].notna()].copy()
    kg_pack = (sl["weight_num"] / sl["packs"]).groupby(sl["item"]).median()
    df["expected_kg"] = df["packs"] * df["item"].map(kg_pack)
    exp = df.groupby("shipment_id")["expected_kg"].sum(min_count=1)
    complete = df.groupby("shipment_id")["expected_kg"].apply(lambda s: s.notna().all())
    ratio = sh["weight_kg"] / exp.where(complete)
    sh["weight_check_ratio"] = ratio
    bad_w = (ratio > 10) | (ratio < 0.1)
    sh["weight_plausible"] = np.where(sh["weight_kg"].isna(), "No weight", np.where(bad_w, "Implausible", "OK"))
    ex = sh[bad_w].sort_values("weight_kg", ascending=False).head(1)
    log("Implausible shipment weights", bad_w.sum(),
        f"Recorded weight compared with packs × that product's median kg per pack (from single-line shipments). "
        f"{bad_w.sum()} shipments are over 10x or under 1/10 of the expected weight, e.g. {ex.index[0]}: "
        f"{ex['weight_kg'].iloc[0]:,.0f} kg recorded where the packs should weigh about "
        f"{exp[ex.index[0]]:,.0f} kg. Kept, flagged, and left out of cost-per-kg rates", "Medium")

    # other columns
    df["insurance"] = pd.to_numeric(df["Line Item Insurance (USD)"], errors="coerce")
    blank_ins = df["insurance"].isna()
    log("Blank insurance", blank_ins.sum(),
        f"All in {sorted(df.loc[blank_ins, 'scheduled'].dt.year.unique().tolist())}: insurance wasn't recorded "
        "in the first two years. Left blank, not zero")
    na_mode = (df["mode"] == "N/A").sum()
    df["mode"] = df["mode"].replace("N/A", "Not recorded")
    log("Shipment mode 'N/A'", na_mode, "Renamed 'Not recorded' and kept as its own group")
    chk = np.isclose(df["line_value"], df["packs"] * df["pack_price"], rtol=0.01, atol=1).mean()
    chk2 = np.isclose(df["pack_price"], df["unit_price"] * df["units_per_pack"], rtol=0.05, atol=0.01).mean()
    log("Line value = packs × pack price", n, f"Holds on {chk:.1%} of lines. Pack price = unit price × units holds "
        f"on only {chk2:.0%}: unit price is rounded to cents (many are $0.01-0.04), so pack price is the one to use")
    zero = (df["line_value"] == 0).sum()
    df["zero_value"] = (df["line_value"] == 0).astype(int)
    log("Lines with zero value", zero, "Kept and flagged (likely donated or replacement stock). Excluded from "
        "freight-as-%-of-value")
    dup = df.drop(columns="line_id").duplicated(keep=False).sum()
    log("Lines identical except for their ID", dup,
        f"{dup // 2} pairs. Kept: they sit in the same shipment with different line IDs and could be genuinely split lines. "
        "Too few to move any number")

    # delivery dates
    df["delay_days"] = (df["delivered"] - df["scheduled"]).dt.days
    rec_before = (df["recorded"] < df["delivered"]).sum()
    log("Delivery recorded before it happened", rec_before, "Off by a day at most. Delivered date used throughout")
    multi = (df.groupby("shipment_id")["scheduled"].nunique() > 1).sum()
    log("Shipments with more than one scheduled date", multi,
        "Lines keep their own schedule; the shipment uses its earliest scheduled date (the first promise)")
    early = df["delay_days"] <= -SUSPECT_EARLY_DAYS
    df["schedule_suspect"] = early.astype(int)
    log(f"Delivered {SUSPECT_EARLY_DAYS}+ days before schedule", early.sum(),
        f"Up to {-df['delay_days'].min()} days early. Almost certainly a stale or mis-keyed schedule, not a fast "
        "delivery. Kept and flagged; they count as on time but are excluded from average-delay figures", "Medium")
    dd = df[df["fulfill_via"] == "Direct Drop"]
    rdc = df[df["fulfill_via"] == "From RDC"]
    log("Direct-drop deliveries land exactly on the scheduled day", (dd["delay_days"] == 0).sum(),
        f"{(dd['delay_days'] == 0).mean():.0%} of direct-from-vendor lines arrive on the exact scheduled day, against "
        f"{(rdc['delay_days'] == 0).mean():.0%} from the regional warehouses. For international air freight that's "
        "not believable: the schedule is often set or revised to the delivery date. So direct-drop on-time rates are "
        "an upper bound. Not changed (there's nothing to change it to), but every late-rate is reported by route and "
        "the model is checked on warehouse shipments on their own (step 5)", "High")

    region = {c: r for r, cs in REGIONS.items() for c in cs}
    missing = set(df["Country"]) - set(region)
    if missing:
        raise ValueError(f"countries without a region: {missing}")
    df = df.rename(columns={"Country": "country", "Vendor": "vendor", "Brand": "brand", "Dosage": "dosage"})
    df["region"] = df["country"].map(region)
    keep = ["line_id", "project_code", "quote_id", "order_id", "shipment_id", "country", "region", "managed_by",
            "fulfill_via", "inco_term", "mode", "quote_sent", "quote_sent_status", "po_sent", "po_sent_status",
            "scheduled", "delivered", "recorded", "delay_days", "schedule_suspect", "product_group", "sub_class",
            "vendor", "item", "molecule", "brand", "dosage", "dosage_form", "units_per_pack", "packs", "line_value",
            "pack_price", "unit_price", "manufacturing_site", "first_line", "insurance", "zero_value",
            "freight_raw_status", "weight_raw_status", "expected_kg"]
    pd.to_pickle({"lines": df[keep], "shipments": sh.reset_index(), "kg_per_pack": kg_pack}, INTERIM / "clean.pkl")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    pd.set_option("display.max_colwidth", 140)
    print(dq[["rule_id", "check", "rows_affected", "impact"]].to_string(index=False))
    print(sh["freight_status"].value_counts(), sh["weight_plausible"].value_counts())


if __name__ == "__main__":
    main()
