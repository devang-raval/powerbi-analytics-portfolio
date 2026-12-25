"""Paths and business rules for the IT service desk SLA project."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILE = "incident_event_log.csv"
DATE_FMT = "%d/%m/%Y %H:%M"   # day first: parsed month-first, 1/3/2016 would become 3 January

# Tickets opened 1 March - 31 May 2016. The days outside that are incomplete.
WINDOW_START = pd.Timestamp("2016-03-01")
WINDOW_END = pd.Timestamp("2016-06-01")          # exclusive
STABLE_SLA = 0.70                                # steady state starts in the first full week at or above this

# The volume dips line up with Brazilian public holidays.
HOLIDAYS = {"2016-03-25": "Good Friday", "2016-04-21": "Tiradentes", "2016-05-01": "Labour Day",
            "2016-05-26": "Corpus Christi"}
BRIDGES = {"2016-04-22": "Bridge (after Tiradentes)", "2016-05-27": "Bridge (after Corpus Christi)"}

# Forecast
HOLDOUT_DAYS = 21
HORIZON_DAYS = 14

# Model & labels
RANDOM_STATE = 42
OOT_SPLIT = pd.Timestamp("2016-05-09")           # out-of-time test: tickets opened from this date
MIN_LEVEL = 30                                   # smaller categories go to "Other"
RISK_TIERS = [(0.50, "High"), (0.25, "Medium")]  # breach probability cut-offs
PING_PONG = 3                                    # reassignments
FREQUENT_CALLER = 20                             # tickets in the 3-month window
MIN_GROUP_TICKETS = 50                           # for the group scorecard
