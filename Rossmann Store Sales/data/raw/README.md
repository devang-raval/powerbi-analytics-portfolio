# Raw data

Raw files aren't committed. Download from the [Rossmann Store Sales](https://www.kaggle.com/c/rossmann-store-sales/data) Kaggle competition (accept the competition rules first) and put these three files in this folder:

- `train.csv`: 1,017,209 rows (daily sales, 1 Jan 2013 to 31 Jul 2015)
- `store.csv`: 1,115 rows (store attributes)
- `test.csv`: 41,088 rows (forecast calendar, 1 Aug to 17 Sep 2015)

`src/step1_ingest_profile.py` checks the columns and the store × day grid, and records each file's MD5 in `reports/data_profile.md`.
