"""Paths and business rules for the marketing campaigns & A/B test project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

BANK_FILE = "bank-additional-full.csv"
AB_FILE = "marketing_AB.csv"

# Bank telemarketing: the file has no year. Rows are in date order (May 2008 - Nov 2010, per the source),
# so a new year starts whenever the month number goes backwards.
FIRST_YEAR = 2008
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
LEAKS = ["duration"]                       # only known after the call, so not used in the model
TRAIN_END = "2009-05"                      # out-of-time split: the bank changes strategy from June 2009
MACRO = ["emp.var.rate", "cons.price.idx", "cons.conf.idx", "euribor3m", "nr.employed"]
AGE_BANDS = [(17, 24, "18-24"), (25, 34, "25-34"), (35, 44, "35-44"), (45, 54, "45-54"), (55, 64, "55-64"),
             (65, 120, "65+")]
RISK_TIERS = [(0.50, "Hot"), (0.20, "Warm")]   # probability of subscribing
CALL_CAPS = [1, 2, 3, 4, 5, 6, 8, 10, 15, 60]
BOOTSTRAPS = 500
RANDOM_STATE = 42

# A/B test: 'ad' = saw the real ad, 'psa' = saw a public service announcement in the same slots (control)
ADS_BANDS = [(1, 1, "1"), (2, 5, "2-5"), (6, 10, "6-10"), (11, 20, "11-20"), (21, 50, "21-50"),
             (51, 100, "51-100"), (101, 200, "101-200"), (201, 100000, "200+")]
ALPHA = 0.05
ROLLOUT_USERS = 1_000_000
