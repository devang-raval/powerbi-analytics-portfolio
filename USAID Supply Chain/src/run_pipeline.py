"""Run the full pipeline: raw file in data/raw -> Power BI tables in data/processed."""
import time

import step1_ingest_profile
import step2_clean
import step3_features
import step4_forecast
import step5_labels
import step6_analysis
import step7_export

STEPS = [
    ("1. Ingest & profile the shipment file", step1_ingest_profile),
    ("2. Clean (logged rules, freight/weight references resolved)", step2_clean),
    ("3. Feature engineering (shipment table, freight allocation)", step3_features),
    ("4. Monthly deliveries forecast, Sep 2015 - Aug 2016", step4_forecast),
    ("5. Late-risk model, freight tier, vendor and country scorecards", step5_labels),
    ("6. Analysis & charts", step6_analysis),
    ("7. Export", step7_export),
]

if __name__ == "__main__":
    for name, module in STEPS:
        t = time.time()
        print(f"\n=== {name} ===")
        module.main()
        print(f"--- done in {time.time() - t:.1f}s")
