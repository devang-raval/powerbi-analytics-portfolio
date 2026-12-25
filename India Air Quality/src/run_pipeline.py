"""Run the full pipeline: raw CSVs in data/raw -> Power BI tables in data/processed."""
import time

import step1_ingest_profile
import step2_clean
import step3_features
import step4_forecast
import step5_labels
import step6_analysis
import step7_export

STEPS = [
    ("1. Ingest & profile raw files", step1_ingest_profile),
    ("2. Clean hourly data (logged rules)", step2_clean),
    ("3. Rebuild daily table, recompute CPCB AQI, calendar features", step3_features),
    ("4. PM2.5 forecast 1/3/7 days ahead + H2 2020 outlook", step4_forecast),
    ("5. Episodes, completeness, city-year scorecard", step5_labels),
    ("6. Analysis & charts", step6_analysis),
    ("7. Export", step7_export),
]

if __name__ == "__main__":
    for name, module in STEPS:
        t = time.time()
        print(f"\n=== {name} ===")
        module.main()
        print(f"--- done in {time.time() - t:.1f}s")
