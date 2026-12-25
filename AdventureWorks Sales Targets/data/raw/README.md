# Raw data

The raw files aren't committed. Put the seven AdventureWorks DW 2022 CSVs in this folder:

`Sales.csv` (57,851 lines), `Targets.csv`, `Salesperson.csv`, `SalespersonRegion.csv`, `Region.csv`, `Reseller.csv` and `Product.csv`.

These are the files behind Microsoft's Power BI "Sales Analysis" sample, also shared on Kaggle as "AdventureWorks DW 2022 CSVs". Despite the extension they're **tab-separated**.

`src/step1_ingest_profile.py` checks each file's columns and records its MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
