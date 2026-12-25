# Raw data

The raw files aren't committed. Download [Air Quality Data in India (2015–2020)](https://www.kaggle.com/datasets/rohanrao/air-quality-data-in-india) from Kaggle and put these three files in this folder:

| File | Size | Used for |
|---|---|---|
| `city_hour.csv` | 66 MB, 707,875 rows | everything (the daily table is rebuilt from it) |
| `city_day.csv` | 2.6 MB, 29,531 rows | only for comparing against the published AQI |
| `stations.csv` | 14 KB | city → state, station counts |

`station_day.csv` and `station_hour.csv` aren't needed.

`src/step1_ingest_profile.py` checks the columns against the expected schema and records each file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
