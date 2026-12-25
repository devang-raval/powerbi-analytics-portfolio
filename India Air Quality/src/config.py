"""Paths, CPCB AQI rules and analysis settings for the India air quality project."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

FOCUS_CITY = "Ahmedabad"
POLLUTANTS = ["PM2.5", "PM10", "NO", "NO2", "NOx", "NH3", "CO", "SO2", "O3", "Benzene", "Toluene", "Xylene"]

# CPCB National AQI
# (concentration low, concentration high) for each index band 0-50, 50-100, 100-200, 200-300, 300-400, 400-500.
# The top band is open-ended, so it keeps the previous band's slope. Capped at 500.
INDEX_BANDS = [(0, 50), (50, 100), (100, 200), (200, 300), (300, 400), (400, 500)]
BREAKPOINTS = {                       # unit: ug/m3, CO in mg/m3
    "PM10":  [0, 50, 100, 250, 350, 430, 510],
    "PM2.5": [0, 30, 60, 90, 120, 250, 380],
    "NO2":   [0, 40, 80, 180, 280, 400, 520],
    "O3":    [0, 50, 100, 168, 208, 748, 1288],
    "CO":    [0, 1, 2, 10, 17, 34, 51],
    "SO2":   [0, 40, 80, 380, 800, 1600, 2400],
    "NH3":   [0, 200, 400, 800, 1200, 1800, 2400],
}
AVG_24H = ["PM10", "PM2.5", "NO2", "SO2", "NH3"]   # daily mean
MAX_8H = ["CO", "O3"]                              # highest 8-hour mean of the day
MIN_HOURS = 16                                     # hours needed for a valid daily value
MIN_8H_HOURS = 6                                   # hours needed for a valid 8-hour window
BUCKETS = [(50, "Good"), (100, "Satisfactory"), (200, "Moderate"), (300, "Poor"), (400, "Very Poor"),
           (500, "Severe")]
FLATLINE_HOURS = 24                                # identical readings for a day or more = stuck sensor

# Calendar
SEASONS = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer", 6: "Monsoon",
           7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Post-monsoon", 11: "Post-monsoon"}
DIWALI = ["2015-11-11", "2016-10-30", "2017-10-19", "2018-11-07", "2019-10-27"]
LOCKDOWN = [("2020-03-25", "2020-04-14", "Lockdown 1"), ("2020-04-15", "2020-05-03", "Lockdown 2"),
            ("2020-05-04", "2020-05-17", "Lockdown 3"), ("2020-05-18", "2020-05-31", "Lockdown 4"),
            ("2020-06-01", "2020-07-01", "Unlock 1")]
PRE_WINDOW = ("01-01", "03-24")                    # same calendar window compared across years
LOCK_WINDOW = ("03-25", "05-31")
BASE_YEARS = [2018, 2019]

REGIONS = {"North": ["Delhi", "Gurugram", "Chandigarh", "Amritsar", "Jaipur", "Lucknow"],
           "West & Central": ["Ahmedabad", "Mumbai", "Bhopal"],
           "East": ["Patna", "Kolkata", "Jorapokhar", "Brajrajnagar", "Talcher"],
           "North-East": ["Guwahati", "Shillong", "Aizawl"],
           "South": ["Bengaluru", "Chennai", "Coimbatore", "Hyderabad", "Amaravati", "Visakhapatnam", "Kochi",
                     "Ernakulam", "Thiruvananthapuram"]}

# Level shifts found while profiling (instrument change or recalibration suspected): kept, but left out of
# before/after comparisons that straddle them
LEVEL_SHIFTS = [("Ahmedabad", ["NO2", "NOx", "SO2"], "2019-12-12")]

# Forecast & labels
MIN_COVERAGE = 0.80                                # PM2.5 days needed in 2018, 2019 and Q1 2020 to be modelled
TRAIN_END = pd.Timestamp("2019-06-30")
TEST_END = pd.Timestamp("2020-03-24")              # stop before lockdown
ALERT_PM25 = 90                                    # above this, PM2.5 alone puts the day in "Poor" or worse
EPISODE_AQI = 200                                  # Poor or worse
EPISODE_DAYS = 3
COMPLETE_MONTH = 0.75                              # share of days with a valid AQI
RANDOM_STATE = 42
