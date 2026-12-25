"""Paths and business rules for the USAID supply chain shipments project."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILE = "SCMS_Delivery_History_Dataset.csv"
DATE_LONG = "%d-%b-%y"        # "2-Jun-06"   (scheduled / delivered / recorded dates)
DATE_US = "%m/%d/%y"          # "9/11/14"    (quote and PO dates)

# Time window
SERIES_START = pd.Timestamp("2007-01-01")     # 2006 is the programme's start-up (65 lines)
LAST_FULL_MONTH = pd.Timestamp("2015-08-01")  # deliveries stop on 14 Sep 2015, so September is partial
HORIZON = 12                                  # forecast Sep 2015 - Aug 2016
BACKTEST_ORIGINS = 4
RANDOM_STATE = 42

# Delivery performance
MATERIAL_LATE_DAYS = 7          # "late" = any day past schedule; "materially late" = more than a week
SUSPECT_EARLY_DAYS = 90         # delivered 90+ days before the schedule: the schedule is probably stale

# Late-risk model (out-of-time)
OOT_SPLIT = pd.Timestamp("2014-01-01")   # train before 2014, test on 2014-2015
MIN_LEVEL = 30                            # categories with fewer shipments are pooled
RISK_TIERS = [(0.30, "High"), (0.12, "Medium")]   # else "Low"

# Labels
FREIGHT_TIERS = [(0.05, "Lean (under 5% of value)"), (0.20, "Typical (5-20%)")]   # else "Expensive (over 20%)"
MIN_VENDOR_SHIPMENTS = 30
MIN_COUNTRY_SHIPMENTS = 30

# Country -> region desk, used for the regional view and row-level security
REGIONS = {
    "Southern Africa": ["South Africa", "Zambia", "Mozambique", "Zimbabwe", "Namibia", "Botswana", "Swaziland",
                        "Malawi", "Lesotho", "Angola"],
    "East Africa": ["Uganda", "Tanzania", "Rwanda", "Ethiopia", "South Sudan", "Kenya", "Burundi", "Sudan"],
    "West & Central Africa": ["Nigeria", "Côte d'Ivoire", "Congo, DRC", "Cameroon", "Ghana", "Mali", "Benin",
                              "Liberia", "Sierra Leone", "Senegal", "Togo", "Burkina Faso", "Guinea"],
    "Latin America & Caribbean": ["Haiti", "Guyana", "Dominican Republic", "Guatemala", "Belize"],
    "Asia, Middle East & N. Africa": ["Vietnam", "Pakistan", "Lebanon", "Libya", "Afghanistan", "Kazakhstan",
                                      "Kyrgyzstan"],
}
REGION_TEAM = {   # demo addresses for the RLS role
    "Southern Africa": "southern.africa@example.com",
    "East Africa": "east.africa@example.com",
    "West & Central Africa": "west.central.africa@example.com",
    "Latin America & Caribbean": "lac.desk@example.com",
    "Asia, Middle East & N. Africa": "asia.mena@example.com",
}
