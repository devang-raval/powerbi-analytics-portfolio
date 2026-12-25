# Raw data

Raw files aren't committed. Download [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and put all 9 CSVs in this folder:

- `olist_orders_dataset.csv`: 99,441 rows
- `olist_order_items_dataset.csv`: 112,650 rows
- `olist_order_payments_dataset.csv`: 103,886 rows
- `olist_order_reviews_dataset.csv`: 99,224 rows
- `olist_products_dataset.csv`: 32,951 rows
- `olist_customers_dataset.csv`: 99,441 rows
- `olist_sellers_dataset.csv`: 3,095 rows
- `olist_geolocation_dataset.csv`: 1,000,163 rows
- `product_category_name_translation.csv`: 71 rows

`src/step1_ingest_profile.py` checks the columns, keys and foreign keys, and records each file's MD5 in `reports/data_profile.md`.
