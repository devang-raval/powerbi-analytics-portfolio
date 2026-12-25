"""Run the full pipeline: raw workbook in data/raw -> Power BI tables in data/processed."""
import time

import step1_ingest_profile
import step2_clean
import step3_features
import step4_forecast
import step5_labels
import step6_analysis
import step7_export

STEPS = [
    ("1. Ingest & profile raw workbook", step1_ingest_profile),
    ("2. Clean (logged rules, reversal pairing)", step2_clean),
    ("3. Invoices, customer features, cohorts", step3_features),
    ("4. Revenue forecast + CLV models (with holdout validation)", step4_forecast),
    ("5. RFM segments, activity status, CLV tiers, product ABC", step5_labels),
    ("6. Analysis & charts", step6_analysis),
    ("7. Export star schema", step7_export),
]

if __name__ == "__main__":
    for name, module in STEPS:
        t = time.time()
        print(f"\n=== {name} ===")
        module.main()
        print(f"--- done in {time.time() - t:.1f}s")
