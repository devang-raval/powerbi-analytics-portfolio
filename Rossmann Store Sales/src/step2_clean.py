"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd

from config import ASSORTMENT_NAME, GAP_END, GAP_START, INTERIM, MONTH_ABBR, PROCESSED, STORE_TYPE_NAME

LOG = []


def log(table, check, rows, action, impact="Low"):
    LOG.append({"table": table, "check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def clean_train():
    t = pd.read_csv(INTERIM / "raw_train.csv", dtype=str)
    zeros = (t["StateHoliday"] == "0").sum()
    log("train", "StateHoliday codes 'no holiday' as the number 0 but holidays as letters a/b/c", zeros,
        "Read as text and mapped to names. Default CSV readers type the column as mixed int/str, which splits "
        "'0' and 0 into two groups and breaks holiday counts", "Medium")
    for c in ["Store", "DayOfWeek", "Sales", "Customers", "Open", "Promo", "SchoolHoliday"]:
        t[c] = t[c].astype(int)
    t["Date"] = pd.to_datetime(t["Date"])

    zero_open = (t["Open"] == 1) & (t["Sales"] == 0)
    log("train", "store marked open but sold nothing", zero_open.sum(),
        "Flagged is_suspect_zero; excluded from averages and model training (a working store doesn't sell 0)", "Medium")
    t["is_suspect_zero"] = zero_open

    per_store = t.groupby("Store").size()
    full = t["Date"].nunique()
    gap_stores = per_store[per_store < full - 1].index
    log("train", f"stores with no rows {GAP_START} to {GAP_END}", len(gap_stores),
        "Flagged is_gap_store. Not filled: the stores were closed for refurbishment, so zeros would be invented "
        "data and averages over the gap would be wrong", "High")
    t["is_gap_store"] = t["Store"].isin(gap_stores)
    one_day = per_store[(per_store == full - 1)].index.tolist()
    log("train", f"store(s) {one_day} missing a single day", len(one_day), "Left as is; one missing day doesn't move anything")

    dup = t.duplicated(["Store", "Date"]).sum()
    log("train", "duplicate Store + Date rows", dup, "None found" if dup == 0 else "Dropped duplicates")

    o = t[(t["Open"] == 1) & ~zero_open]
    z = o.groupby("Store")["Sales"].transform(lambda s: (s - s.median()) / (s.quantile(0.75) - s.quantile(0.25)))
    extreme = (z.abs() > 6).sum()
    log("train", "open-day sales more than 6 IQRs from the store's own median", extreme,
        "Kept: they cluster before closures and holidays, which are real demand spikes the model should learn")
    return t


def promo2_months(interval):
    if pd.isna(interval):
        return ""
    return ",".join(str(MONTH_ABBR[m]) for m in interval.split(","))


def clean_store():
    s = pd.read_csv(INTERIM / "raw_store.csv")
    no_dist = s["CompetitionDistance"].isna()
    log("store", "CompetitionDistance missing", no_dist.sum(),
        "Treated as 'no competitor recorded'; distance left NULL, has_competitor_data = False")
    s["has_competitor_data"] = ~no_dist

    no_since = s["CompetitionOpenSinceYear"].isna() & ~no_dist
    log("store", "competitor distance known but opening date missing", no_since.sum(),
        "Assumed the competitor was already open before Jan 2013 (flag comp_open_date_assumed)", "Medium")
    s["comp_open_date_assumed"] = no_since
    old = s["CompetitionOpenSinceYear"] < 1990
    log("store", "competitor opening year before 1990 (min is 1900)", old.sum(),
        "Kept as 'long-established'; the exact year doesn't matter once it predates the data")
    s["comp_open_date"] = pd.to_datetime(dict(year=s["CompetitionOpenSinceYear"].fillna(1900).clip(lower=1990),
                                              month=s["CompetitionOpenSinceMonth"].fillna(1), day=1))
    s.loc[no_dist, "comp_open_date"] = pd.NaT

    p2 = s["Promo2"] == 1
    log("store", "Promo2 fields blank where Promo2 = 0", (~p2).sum(), "Expected; left blank")
    s["promo2_start"] = pd.NaT
    yr, wk = s.loc[p2, "Promo2SinceYear"].astype(int), s.loc[p2, "Promo2SinceWeek"].astype(int)
    s.loc[p2, "promo2_start"] = pd.to_datetime(yr.astype(str) + "-W" + wk.astype(str).str.zfill(2) + "-1",
                                               format="%G-W%V-%u")
    sept = s["PromoInterval"].fillna("").str.contains("Sept").sum()
    log("store", "PromoInterval uses 'Sept' (not 'Sep')", sept, "Mapped explicitly in config.MONTH_ABBR")
    s["promo2_months"] = s["PromoInterval"].map(promo2_months)

    s["store_type"] = s["StoreType"].map(STORE_TYPE_NAME)
    s["assortment"] = s["Assortment"].map(ASSORTMENT_NAME)
    return s


def clean_test():
    te = pd.read_csv(INTERIM / "raw_test.csv", dtype=str)
    te["Date"] = pd.to_datetime(te["Date"])
    miss = te["Open"].isna()
    log("test", f"Open blank in forecast calendar (store {sorted(te.loc[miss, 'Store'].unique())})", miss.sum(),
        "Assumed open: all are ordinary weekdays with no holiday, and the store is open the days around them")
    te["Open"] = te["Open"].fillna("1")
    for c in ["Id", "Store", "DayOfWeek", "Open", "Promo", "SchoolHoliday"]:
        te[c] = te[c].astype(int)
    return te


def main():
    t, s, te = clean_train(), clean_store(), clean_test()
    t.to_csv(INTERIM / "clean_train.csv", index=False)
    s.to_csv(INTERIM / "clean_store.csv", index=False)
    te.to_csv(INTERIM / "clean_test.csv", index=False)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "table", "check", "rows_affected"]].to_string(index=False))


if __name__ == "__main__":
    main()
