# Raw data

The raw file isn't committed. Download [Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) from Kaggle (IBM sample data) and put `WA_Fn-UseC_-Telco-Customer-Churn.csv` (7,043 rows, 21 columns, about 1 MB) in this folder.

`src/step1_ingest_profile.py` checks the columns against the expected schema and records the file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
