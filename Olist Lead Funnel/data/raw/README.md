# Raw data

The four source files, as downloaded from Kaggle (CC BY-NC-SA 4.0).

From [Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist):

- `olist_marketing_qualified_leads_dataset.csv`: 8,000 rows
- `olist_closed_deals_dataset.csv`: 842 rows

From [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce):

- `olist_orders_dataset.csv`: 99,441 rows
- `olist_order_items_dataset.csv`: 112,650 rows

`src/step1_ingest_profile.py` checks the columns and records each file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
