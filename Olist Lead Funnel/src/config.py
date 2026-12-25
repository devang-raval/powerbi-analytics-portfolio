"""Paths and business rules for the lead funnel project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"      # working files between steps
PROCESSED = ROOT / "data" / "processed"  # tables Power BI loads
REPORTS = ROOT / "reports"

RAW_FILES = {
    "mql": "olist_marketing_qualified_leads_dataset.csv",
    "deals": "olist_closed_deals_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
}

# Closed deals are only recorded from Dec 2017, so earlier leads look unconverted.
VALID_COHORT_START = "2018-01-01"

# Order data effectively stops at the end of Aug 2018 (Sep/Oct hold ~20 orders).
ORDERS_CUTOFF = "2018-08-31"

# A seller is rated on their first 90 days of sales after the deal is won.
VALUE_WINDOW_DAYS = 90

# Order statuses that never turned into revenue.
NON_REVENUE_STATUS = {"canceled", "unavailable"}

# Seller tiers on 90-day GMV (R$), near the median and 75th percentile, rounded.
VALUE_TIERS = [(250, "Low"), (1000, "Mid"), (float("inf"), "High")]

# Lead tiers are cut on the training-period score distribution.
HOT_SHARE, WARM_SHARE = 0.20, 0.30   # top 20% Hot, next 30% Warm, rest Cold

FORECAST_HORIZON_DAYS = 56           # 8 weeks
BACKTEST_DAYS = 28                   # hold out the last 4 weeks of data

ORIGIN_MAP = {
    # raw value: (display name, channel group)
    "organic_search": ("Organic Search", "Organic & Owned"),
    "direct_traffic": ("Direct", "Organic & Owned"),
    "email": ("Email", "Organic & Owned"),
    "referral": ("Referral", "Organic & Owned"),
    "paid_search": ("Paid Search", "Paid Media"),
    "display": ("Display", "Paid Media"),
    "other_publicities": ("Other Publicity", "Paid Media"),
    "social": ("Social", "Social"),
    "other": ("Other", "Other"),
    "unknown": ("Unattributed", "Unattributed"),
}
