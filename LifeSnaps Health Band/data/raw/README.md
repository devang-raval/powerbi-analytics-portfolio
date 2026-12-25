# Raw data

The raw files aren't committed. Download `rais_anonymized.zip` (615 MB) from Zenodo: record 6826682, **version 4** (version 4 fixed a bug in the CSV export). The licence is CC BY 4.0.

Unzip it, then copy these files into this folder:

- `csv_rais_anonymized/daily_fitbit_sema_df_unprocessed.csv` (7,410 rows)
- `csv_rais_anonymized/hourly_fitbit_sema_df_unprocessed.csv` (159,508 rows)
- `scored_surveys/panas.csv`, `stai.csv`, `personality.csv`, `ttm.csv`, `breq.csv`

The 9.7 GB MongoDB dump (`mongo_rais_anonymized/fitbit.bson`) isn't needed. The CSVs already hold the same Fitbit data at daily and hourly level.

`src/step1_ingest_profile.py` checks the columns and records each file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.

Cite: Yfantidou, S. et al. *LifeSnaps, a 4-month multi-modal dataset capturing unobtrusive snapshots of our lives in the wild.* Scientific Data 9, 663 (2022).
