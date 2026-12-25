"""Write the tables that Power BI loads."""
import pandas as pd

from config import AGE_BANDS, INTERIM, MACRO, PROCESSED


def main():
    b = pd.read_pickle(INTERIM / "bank_labelled.pkl")
    keep = (["call_id", "year_month", "year", "month_num", "quarter", "period", "age", "age_band", "job", "marital",
             "education", "default", "housing", "loan", "has_any_loan", "contact", "day_of_week",
             "calls_this_campaign", "calls_band", "previous", "contacted_before", "pdays", "prev_outcome",
             "duration", "duration_min"] + MACRO + ["rate_band", "subscribed", "lead_score", "lead_tier", "oot_score"])
    f = b[keep].rename(columns={c: c.replace(".", "_") for c in MACRO})
    f.insert(2, "month_start", pd.to_datetime(f["year_month"] + "-01").dt.date)
    f["age_band_sort"] = f["age_band"].map({x[2]: i for i, x in enumerate(AGE_BANDS, 1)})
    f["lead_tier_sort"] = f["lead_tier"].map({"Hot": 1, "Warm": 2, "Cold": 3})
    f["calls_band_sort"] = f["calls_band"].map({"1": 1, "2": 2, "3": 3, "4-5": 4, "6-10": 5, "11+": 6})
    f["pdays"] = f["pdays"].astype("Int64")
    assert f[["age_band_sort", "lead_tier_sort", "calls_band_sort"]].notna().all().all()

    team = pd.DataFrame({"contact": ["cellular", "telephone"], "team": ["Mobile outreach", "Landline outreach"],
                         "team_email": ["mobile.team@bank-demo.pt", "landline.team@bank-demo.pt"]})

    out = {"fact_bank_call": f, "dim_contact_team": team}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"{name:<22} {len(df):>8,} rows")
    cube = pd.read_csv(PROCESSED / "fact_ab_cube.csv")
    ab = pd.read_pickle(INTERIM / "ab_features.pkl")
    assert cube["users"].sum() == len(ab) and cube["conversions"].sum() == ab["converted"].sum()
    assert f["call_id"].is_unique and set(f["contact"]) == set(team["contact"])
    print(f"fact_ab_cube           {len(cube):>8,} rows (covers {cube['users'].sum():,} users)")


if __name__ == "__main__":
    main()
