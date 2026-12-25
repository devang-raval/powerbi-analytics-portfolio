# Raw data

The raw file isn't committed. Put `SCMS_Delivery_History_Dataset.csv` (10,324 rows) in this folder.

It's USAID's **Supply Chain Shipment Pricing Data** from the Supply Chain Management System (SCMS) project, also shared on Kaggle under that name. The original catalog page on data.usaid.gov may no longer be online.

Two things to know before opening it:

- **Line endings:** it's UTF-8 with a byte-order mark and **CR-only line endings**. A default CSV read sees one long line.
- **Freight and weight columns:** they're text. They mix numbers with `See DN-304 (ID#:10589)`, `Freight Included in Commodity Cost`, `Invoiced Separately` and `Weight Captured Separately`.

`src/step1_ingest_profile.py` checks the columns and records the MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
