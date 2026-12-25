# Olist e-commerce operations

About 98,000 orders from the Olist marketplace, January 2017 to August 2018. The report looks at which deliveries run late, what that does to reviews, and what operations could change.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** 8.5% of orders arrive late or never arrive, and late orders score 2.2 stars against 4.3. The delay happens with the carrier, not the seller.

## What I found

- **The usual late rate hides 1,700 orders.** Counting delivered orders only gives 6.8%. Adding the ones that never arrived makes it 8.5%.
- **Late orders do the damage to reviews.** They are 1 in 12 orders but more than a third of the 1-2 star reviews.
- **Lateness comes in shocks.** 14% in November 2017 (Black Friday), 15% in February and 21% in March 2018. Most other months sit between 5% and 9%.
- **The carrier holds late orders 20 days longer.** With the seller the gap is under 3 days.
- **Rio stands out.** 14.7% of its orders are late, more than double São Paulo.
- **The long delivery promise is doing real work.** Orders arrive about 12 days early on average, but taking 5 days off the promise nearly doubles the late share, from 8.5% to 16.3%.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Orders, sales, late share and reviews, with a KPI switch on the trend |
| Delivery | Map of Brazil, worst states, and days with the seller against the carrier |
| Breakdown | Decomposition tree for late orders |
| Promise date | What happens if the promised date is shortened |
| Reviews | Stars by arrival time, complaint topics and the comments themselves |
| Categories | Late share and bad reviews by category and seller |
| Late risk | A risk score for new orders and how it did on unseen ones |
| Forecast | Weekly orders for the next 12 weeks, by category |
| Data checks | The cleaning log |

Right-click an order for its details, or hover over a state for its card.

![Delivery page](images/dashboard/02_delivery.jpg)

![Promise date page](images/dashboard/04_promise_date.jpg)

![Reviews page](images/dashboard/05_reviews.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Four facts (orders, items, payments, reviews) and six dimensions, joined on whole-number keys instead of the original 32-character hashes.
- One `dim_state` table serves both customer and seller. The seller side is inactive and switched on with `USERELATIONSHIP`.

**DAX and report features**

- The promise slider recalculates the late share from every order's own days early or late, so it follows all the filters.
- Field parameters switch the KPI on the trend chart and the driver on the reviews page.
- Calculation group for prior month, same month last year and rolling 3 months.
- Map colours, table bars and the slider's highlighted column come from measures.
- Row-level security by region manager.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/Olist Ecommerce Operations.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 45 seconds.

## Data

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle, CC BY-NC-SA 4.0. Region-manager emails are made up for the security role.
