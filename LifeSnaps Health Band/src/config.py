"""Paths and rules for the LifeSnaps health band project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

DAILY = "daily_fitbit_sema_df_unprocessed.csv"
HOURLY = "hourly_fitbit_sema_df_unprocessed.csv"
SURVEYS = ["panas", "stai", "personality", "ttm", "breq"]

# Wear time comes from heart-rate minutes. On days the band is off, Fitbit still reports ~1,600 kcal.
VALID_DAY_HR_MINUTES = 600        # 10 h with a heart-rate signal = a valid day (accelerometry convention)

# everyone is followed for 8 weeks from their first valid day
WINDOW_DAYS = 56
DROPOUT_GAP_DAYS = 14             # 14 straight days without a valid day = dropped out (event day = first missed day)
ROUND2_FROM = "2021-09-01"        # first valid day on/after this = Round 2

# Personal baselines
BASELINE_DAYS = 28                # previous days only
BASELINE_MIN_DAYS = 7
STRAIN_Z = 1.5                    # resting HR this many personal SDs above baseline
STRAIN_BPM = 3                    # ... and at least this many bpm above it
SHORT_SLEEP_H = 6.0

# Labels
ENGAGEMENT_TIERS = [(0.8, "Consistent (80%+ of days)"), (0.5, "Partial (50-80%)")]   # else "Low (under 50%)"
STEP_BANDS = [(0, "Sedentary (<5k)"), (5000, "Low active (5-7.5k)"), (7500, "Somewhat active (7.5-10k)"),
              (10000, "Active (10k+)")]
DISENGAGE_HORIZON = 7             # fading, on days the band was worn:
FADE_MAX_DAYS = 3                 # valid on 3 or fewer of the next 7 days
RANDOM_STATE = 42

# demo coordinators for row-level security
COORDINATORS = ["coordinator.a@example.com", "coordinator.b@example.com", "coordinator.c@example.com"]
