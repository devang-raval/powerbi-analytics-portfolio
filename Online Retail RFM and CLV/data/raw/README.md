# Raw data

The raw file isn't committed. Download [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) from the UCI Machine Learning Repository and put `online_retail_II.xlsx` (45 MB, two sheets: "Year 2009-2010" and "Year 2010-2011", 1,067,371 rows in total) in this folder.

`src/step1_ingest_profile.py` parses the workbook once, caches it as `data/interim/raw_lines.pkl`, checks the columns, and records the file's MD5 in `reports/data_profile.md`.
