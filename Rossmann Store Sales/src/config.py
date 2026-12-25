"""Paths and business rules for the Rossmann store sales project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILES = {"train": "train.csv", "store": "store.csv", "test": "test.csv"}

# 180 stores have no rows from 1 Jul to 31 Dec 2014 (closed for refurbishment
# per the data provider). Known gap, not zero sales.
GAP_START, GAP_END = "2014-07-01", "2014-12-31"

# hold out the last 6 weeks, same length as the real forecast
BACKTEST_START = "2015-06-20"
FORECAST_START, FORECAST_END = "2015-08-01", "2015-09-17"

MONTH_ABBR = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
              "Sept": 9, "Oct": 10, "Nov": 11, "Dec": 12}

STORE_TYPE_NAME = {"a": "Type A", "b": "Type B (large / Sunday)", "c": "Type C", "d": "Type D"}
ASSORTMENT_NAME = {"a": "Basic", "b": "Extra", "c": "Extended"}
STATE_HOLIDAY_NAME = {"0": "None", "a": "Public holiday", "b": "Easter", "c": "Christmas"}

# Label thresholds
GROWTH_BAND = 0.05            # +-5% YoY = "Stable"
COMPETITOR_WINDOW_WEEKS = 8   # before/after window for the competitor-opening event study
