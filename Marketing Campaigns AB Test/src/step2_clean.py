"""Clean the bank calls and the A/B test. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd
from scipy import stats

from config import FIRST_YEAR, INTERIM, MONTHS, PROCESSED

LOG = []


def log(source, check, rows, action, impact="Low"):
    LOG.append({"source": source, "check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def clean_bank(b):
    dup = b.duplicated()
    log("Bank", "Fully duplicated calls (all 21 columns, including call length in seconds)", dup.sum(),
        "Dropped. With no customer ID, two genuinely different calls matching on every field down to the second "
        "is far less likely than a double-loaded row")
    b = b[~dup].reset_index(drop=True)

    # timeline from row order
    m = b["month"].map({k: i for i, k in enumerate(MONTHS, 1)})
    year = FIRST_YEAR + (m.diff() < 0).cumsum()
    b["year"] = year
    b["month_num"] = m
    b["year_month"] = year.astype(str) + "-" + m.astype(str).str.zfill(2)
    blocks = (b["year_month"] != b["year_month"].shift()).sum()
    log("Bank", "No year column", len(b),
        f"Rebuilt from row order: the file is sorted by date, so a new year starts each time the month goes "
        f"backwards. Gives {b['year_month'].min()} to {b['year_month'].max()} in {blocks} unbroken monthly blocks, "
        "matching the documented May 2008 - Nov 2010 range", "Medium")

    unk = {c: int((b[c] == "unknown").sum()) for c in ["job", "marital", "education", "default", "housing", "loan"]}
    log("Bank", "'unknown' used as a category", sum(unk.values()),
        "Kept as its own level ('Not recorded'): dropping rows would bias the sample, and in 'default' unknown "
        f"is informative. By column: {', '.join(f'{k} {v:,}' for k, v in unk.items() if v)}")
    for c in unk:
        b[c] = b[c].replace("unknown", "Not recorded")

    dy = (b["default"] == "yes").sum()
    log("Bank", "'default' = yes", dy,
        f"Only {dy} customers in {len(b):,}, so 'yes' is merged with 'Not recorded' into 'yes or unknown'. "
        "The useful split is 'known no default' vs the rest")
    b["default"] = np.where(b["default"] == "no", "no", "yes or unknown")

    nev = (b["pdays"] == 999).sum()
    log("Bank", "pdays = 999 means 'never contacted before'", nev,
        "Replaced with null plus a contacted_before flag. Left as 999, the number would be read as 'contacted "
        "999 days ago' and dominate any average or model", "Medium")
    b["contacted_before"] = (b["pdays"] != 999).astype(int)
    b["pdays"] = b["pdays"].where(b["pdays"] != 999)

    z = (b["duration"] == 0).sum()
    log("Bank", "Call length (duration) is only known after the call", len(b),
        f"Excluded from every model. It is recorded after the outcome ({z} calls of 0 seconds are all 'no'), so it "
        "would leak the answer. Kept for analysis only", "High")

    b["subscribed"] = (b["y"] == "yes").astype(int)
    b.insert(0, "call_id", np.arange(1, len(b) + 1))
    return b.drop(columns=["y"])


def clean_ab(a):
    a = a.drop(columns=[c for c in a.columns if c.startswith("Unnamed")])
    log("A/B", "Unnamed row-index column", len(a), "Dropped (a saved pandas index, not data)")
    log("A/B", "Duplicate user ids", a["user id"].duplicated().sum(), "None found; each user appears once")
    a = a.rename(columns={"user id": "user_id", "test group": "group", "total ads": "total_ads",
                          "most ads day": "most_ads_day", "most ads hour": "most_ads_hour"})
    a["converted"] = a["converted"].astype(int)

    share = (a["group"] == "psa").mean()
    log("A/B", "Unequal group sizes", int((a["group"] == "psa").sum()),
        f"Control (PSA) is {share:.1%} of users. That's a deliberate hold-out, not a sample-ratio problem (the "
        "split is the design), but it sets the test's power: the minimum detectable effect is computed in step 4")

    # exposure should look the same in both groups
    ks = stats.ks_2samp(a.loc[a.group == "ad", "total_ads"], a.loc[a.group == "psa", "total_ads"])
    p_day = stats.chi2_contingency(pd.crosstab(a["group"], a["most_ads_day"]))[1]
    p_hour = stats.chi2_contingency(pd.crosstab(a["group"], a["most_ads_hour"]))[1]
    med = a.groupby("group")["total_ads"].median()
    gap = lambda c: (pd.crosstab(a[c], a["group"], normalize="columns").pipe(lambda t: (t["ad"] - t["psa"]).abs().max()))
    log("A/B", "Randomisation check: do both groups get the same exposure?", len(a),
        f"Median impressions: ad {med['ad']:.0f}, PSA {med['psa']:.0f}; KS statistic {ks.statistic:.3f} "
        f"(p={ks.pvalue:.2g}); busiest-day mix differs by up to {gap('most_ads_day') * 100:.1f} percentage points (p={p_day:.2g}), "
        f"hour mix by up to {gap('most_ads_hour') * 100:.1f} (p={p_hour:.2g}). With 588k users tiny gaps are "
        "'significant'; these are small but real, so step 4 reports the lift both raw and re-weighted to the same "
        "day and exposure mix", "Medium")

    hi = (a["total_ads"] > 1000).sum()
    log("A/B", "Extreme exposure (over 1,000 impressions)", hi,
        f"Kept (max {a['total_ads'].max():,}). Grouped into exposure bands so a handful of heavy users can't "
        "drive any average")
    return a


def main():
    bank = clean_bank(pd.read_pickle(INTERIM / "raw_bank.pkl"))
    ab = clean_ab(pd.read_pickle(INTERIM / "raw_ab.pkl"))
    bank.to_pickle(INTERIM / "bank_clean.pkl")
    ab.to_pickle(INTERIM / "ab_clean.pkl")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "source", "check", "rows_affected"]].to_string(index=False))
    print(dq.loc[dq.check.str.startswith("Randomisation"), "action"].iloc[0])


if __name__ == "__main__":
    main()
