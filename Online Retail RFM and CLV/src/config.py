"""Paths and business rules for the Online Retail RFM & CLV project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILE = "online_retail_II.xlsx"
COLUMNS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]

# The two sheets overlap: 1-9 Dec 2010 appears in both.
OVERLAP_START, OVERLAP_END = "2010-12-01", "2010-12-10"
OVERLAP_KEEP_SHEET = "Year 2010-2011"

# Stock codes that are fees, postage, adjustments or tests, not merchandise.
SERVICE_CODES = {"POST", "DOT", "M", "C2", "D", "S", "BANK CHARGES", "ADJUST", "ADJUST2", "AMAZONFEE", "PADS", "CRUK",
                 "TEST001", "TEST002", "B", "SP1002", "m"}
SERVICE_PREFIXES = ("GIFT_", "DCGS", "TEST")

COUNTRY_FIX = {"EIRE": "Ireland", "RSA": "South Africa", "USA": "United States", "Korea": "South Korea",
               "European Community": "Unspecified (EU)", "West Indies": "Caribbean"}

# The last month is cut off on 9 Dec 2011
LAST_FULL_MONTH = "2011-11"
SNAPSHOT_DATE = "2011-12-10"   # "today" for recency and CLV

# CLV model: calibration / holdout split for validating it
CLV_HOLDOUT_START = "2011-06-10"   # last 26 weeks held out
CLV_HORIZON_WEEKS = 26             # predict the next 6 months
CLV_MONTHLY_DISCOUNT = 0.01

# Revenue forecast
FORECAST_MONTHS = 6
BACKTEST_MONTHS = 6
