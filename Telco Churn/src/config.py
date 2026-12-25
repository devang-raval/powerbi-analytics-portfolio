"""Paths and business rules for the Telco churn project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILE = "WA_Fn-UseC_-Telco-Customer-Churn.csv"

ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport"]
STREAMING = ["StreamingTV", "StreamingMovies"]
SERVICES = ["PhoneService", "MultipleLines", "InternetService"] + ADDONS + STREAMING

TENURE_BANDS = [(0, 6, "0-6 months"), (7, 12, "7-12 months"), (13, 24, "1-2 years"), (25, 48, "2-4 years"),
                (49, 72, "4-6 years")]

# Model & labels
TEST_SIZE = 0.25
RANDOM_STATE = 42
RISK_TIERS = [(0.50, "High"), (0.25, "Medium")]   # churn probability cut-offs
HIGH_VALUE_SHARE = 0.25                           # top 25% by expected 12-month revenue

# Forecast
FORECAST_MONTHS = 12
BOOTSTRAPS = 300
