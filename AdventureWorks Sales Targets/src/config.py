"""Paths and business rules for the AdventureWorks sales vs target project."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

FILES = ["Sales", "Targets", "Salesperson", "SalespersonRegion", "Region", "Reseller", "Product"]
DATE_FMT = "%A, %B %d, %Y"                 # "Friday, August 25, 2017"
FY_START_MONTH = 7                         # AdventureWorks fiscal year runs July - June (FY2020 = Jul 2019 - Jun 2020)
AS_OF = pd.Timestamp("2020-05-31")         # last day of sales data

# Forecast
BACKTEST_MONTHS = 12
HORIZON_END = pd.Timestamp("2021-06-01")   # through the end of FY2021
BOOTSTRAPS = 1000
RANDOM_STATE = 42

# Labels
ATTAIN_TIERS = [(1.0, "On or above target"), (0.8, "Near target")]  # else "Below target"
REALISM_TIERS = [(2.0, "Stretch (over 2x last year)"), (1.2, "Ambitious (1.2-2x)")]  # else "Achievable (<1.2x)"
MARGIN_TIERS = [(0.0, "Loss at list price"), (0.10, "Thin (0-10%)")]  # else "Healthy (10%+)"
ABC = [(0.70, "A"), (0.90, "B")]           # cumulative share of sales; else "C"
OVERDUE_FACTOR = 1.5                       # overdue when days since last order > 1.5x the reseller's usual gap
DORMANT_DAYS = 180
