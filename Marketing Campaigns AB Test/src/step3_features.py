"""Features known before a call is made, and exposure and time-of-day bands for the A/B test."""
import numpy as np
import pandas as pd

from config import ADS_BANDS, AGE_BANDS, INTERIM


def band(x, bands):
    out = pd.Series(pd.NA, index=x.index, dtype="object")
    for lo, hi, name in bands:
        out[(x >= lo) & (x <= hi)] = name
    return out


def main():
    b = pd.read_pickle(INTERIM / "bank_clean.pkl")
    b["age_band"] = band(b["age"], AGE_BANDS)
    b["prev_outcome"] = b["poutcome"].map({"nonexistent": "Never contacted", "failure": "Said no last time",
                                           "success": "Said yes last time"})
    b["calls_this_campaign"] = b["campaign"]
    b["calls_band"] = pd.cut(b["campaign"], [0, 1, 2, 3, 5, 10, 100], labels=["1", "2", "3", "4-5", "6-10", "11+"]
                             ).astype(str)
    b["has_any_loan"] = ((b["housing"] == "yes") | (b["loan"] == "yes")).astype(int)
    b["is_student_or_retired"] = b["job"].isin(["student", "retired"]).astype(int)
    b["rate_band"] = pd.cut(b["euribor3m"], [0, 1, 2, 4, 6], labels=["<1%", "1-2%", "2-4%", "4%+"]).astype(str)
    b["period"] = np.where(b["year_month"] <= "2009-05", "Mass calling (May 08 - May 09)",
                           "Targeted (Jun 09 - Nov 10)")
    b["quarter"] = b["year"].astype(str) + "-Q" + ((b["month_num"] - 1) // 3 + 1).astype(str)
    b["duration_min"] = (b["duration"] / 60).round(2)
    assert b["age_band"].notna().all()

    a = pd.read_pickle(INTERIM / "ab_clean.pkl")
    a["ads_band"] = band(a["total_ads"], ADS_BANDS)
    a["ads_band_sort"] = a["ads_band"].map({b[2]: i for i, b in enumerate(ADS_BANDS, 1)})
    a["daypart"] = pd.cut(a["most_ads_hour"], [-1, 5, 11, 17, 23],
                          labels=["Night (0-5)", "Morning (6-11)", "Afternoon (12-17)", "Evening (18-23)"]).astype(str)
    assert a["ads_band"].notna().all()

    b.to_pickle(INTERIM / "bank_features.pkl")
    a.to_pickle(INTERIM / "ab_features.pkl")
    print(b.groupby("period")["subscribed"].agg(["size", "mean"]).round(3))
    print(a.groupby(["ads_band", "group"])["converted"].mean().unstack().round(4))


if __name__ == "__main__":
    main()
