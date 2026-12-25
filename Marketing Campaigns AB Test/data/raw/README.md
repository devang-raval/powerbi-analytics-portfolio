# Raw data

The raw files aren't committed. Put these in this folder:

| File | Source | Size |
|---|---|---|
| `bank-additional-full.csv` (+ `bank-additional-names.txt`) | [UCI Bank Marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing), inside `bank-additional.zip` | 5.8 MB, 41,188 rows, `;`-separated |
| `marketing_AB.csv` | [Kaggle: Marketing A/B Testing](https://www.kaggle.com/datasets/faviovaz/marketing-ab-testing) | 22 MB, 588,101 rows |

`src/step1_ingest_profile.py` checks the columns against the expected schema and records each file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
