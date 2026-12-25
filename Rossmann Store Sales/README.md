# Rossmann store sales

Daily sales for 1,115 Rossmann drugstores in Germany, January 2013 to July 2015. The report covers promotions, new competitors and a 6-week forecast for each store.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** A typical store sells 39% more on a promo day, but the lift depends a lot on the store. A new competitor costs about 7% of sales, and 18% if it opens within 500 metres.

## What I found

- **2014 only looks like a bad year.** Raw sales fell 5.3% because 180 stores have no data from July to December. Comparing the same stores, sales grew 2.8%.
- **Promo lift is 20% more shoppers and 15% bigger baskets.** Large Type B stores gain only 14%.
- **Distance to a competitor says nothing on its own. An opening does.** Sales drop 6.8% afterwards, against almost no change on random dates.
- **Promo2 shows no clear effect.** Stores in the coupon scheme sell 11% less, but their months with and without it are nearly the same.
- **Forecast error is 11.7%** (RMSPE), against 13.8% for the best simple method. August to mid-September 2015 comes to €241.7m, 2.8% above last year.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Like-for-like sales, store types and the weekly pattern |
| Promotions | Promo days against normal days, and shoppers against basket size |
| Promo planner | Where extra promo days would earn most |
| Competition | What happened after a competitor opened |
| Stores | Top stores, share of sales and growth |
| Forecast | 6 weeks ahead, for the chain or one store |
| Accuracy | The forecast against six weeks it had not seen |
| Data notes | The cleaning log and the 2014 gap |

Right-click a store for its detail page, or hover over a dot for its card.

![Promotions page](images/dashboard/02_promotions.jpg)

![Competition page](images/dashboard/04_competition.jpg)

![Forecast page](images/dashboard/06_forecast.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- History, forecast and backtest are separate facts sharing the same Date and Store dimensions.
- Store labels (promo response, growth, competitor impact) sit on `dim_store`, so they work as filters everywhere.

**DAX and report features**

- Like-for-like measures next to the raw ones, so the 2014 gap stays visible.
- Promo planner: `SUMX` over stores, using each store's own sales per day and its own promo lift.
- Top N slider with `RANKX`, and a running share of sales.
- Forecast error measures (RMSPE, WAPE, bias) that follow the filters.
- Calculation group for last year, growth, month to date and year to date.
- Row-level security by area manager.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Rebuild it

The data comes from a Kaggle competition, so the data tables and the `.pbix` are not in this repo. The pictures above show the finished report.

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 1.5 minutes and writes the tables to `data/processed`. Then load them into Power BI Desktop with [power_query.m](powerbi/power_query.m) and add the measures from [measures.dax](powerbi/measures.dax).

## Data

[Rossmann Store Sales](https://www.kaggle.com/c/rossmann-store-sales/data) competition on Kaggle. Amounts are assumed to be in euros. Area-manager emails are made up for the security role.
