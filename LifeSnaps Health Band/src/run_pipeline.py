"""Run the full pipeline: raw files in data/raw -> Power BI tables in data/processed."""
import time

import step1_ingest_profile
import step2_clean
import step3_features
import step4_forecast
import step5_labels
import step6_analysis
import step7_export

STEPS = [
    ("1. Ingest & profile the daily, hourly and survey files", step1_ingest_profile),
    ("2. Clean (wear time, sleep, demographics, logged rules)", step2_clean),
    ("3. Feature engineering (study clock, personal baselines, engagement)", step3_features),
    ("4. Engagement curve forecast (out-of-cohort) and next-day resting HR", step4_forecast),
    ("5. Day status, activity band, engagement tier, fading-risk model", step5_labels),
    ("6. Analysis & charts", step6_analysis),
    ("7. Export", step7_export),
]

if __name__ == "__main__":
    for name, module in STEPS:
        t = time.time()
        print(f"\n=== {name} ===")
        module.main()
        print(f"--- done in {time.time() - t:.1f}s")
