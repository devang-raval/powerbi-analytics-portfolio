# Telco churn and revenue at risk

7,043 customers of a telecom company. The report shows who leaves, why, what it costs, and who to call first.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** 26.5% of customers left, taking 30.5% of monthly revenue. Month-to-month contracts and fiber internet drive most of it.

## What I found

- **New month-to-month customers leave most.** 55% are gone in the first six months. On a two-year contract, 3% leave in total.
- **Fiber is a problem, and price does not explain it.** At the same $70-90 bill, 51% of fiber customers leave against 7% on DSL.
- **Two add-ons go with staying:** online security and tech support, even with everything else held equal.
- **The score is useful.** Calling the riskiest 30% reaches two thirds of the people who leave.
- **Revenue falls 15% in a year** if nothing changes, from $317k to $270k a month.
- **A one-year contract offer has a ceiling.** For 484 high-risk customers, it breaks even at about $12 off a month.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Churn rate, revenue lost and where it comes from |
| Drivers | Churn by any of eight factors |
| Explore | Decomposition tree for the lost revenue |
| Services | Churn with and without each service |
| Model | What drives churn with everything else held equal |
| Forecast | Monthly revenue over 12 months, and how long customers stay |
| Action list | Who to call first, with a score slider |
| Offer | What a contract offer could save |
| Data quality | The cleaning log |

Right-click a customer for a detail page.

![Model page](images/dashboard/04_model.jpg)

![Forecast page](images/dashboard/05_forecast.jpg)

![Action list page](images/dashboard/06_action_list.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- One row per customer in `dim_customer`, and a long customer-by-service table, so one chart covers all nine services.
- No date table: the source is a single snapshot, so time is months since joining.

**DAX and report features**

- `CROSSFILTER` inside two measures works out churn per service without a two-way relationship in the model.
- Field parameter for the churn driver.
- Sliders for the risk score and for the share who accept the offer.
- Calculation group that shows any measure as a value, a gap to all customers, or an index.
- Row-level security by team.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/Telco Churn.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 30 seconds.

## Data

[Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn), IBM sample data on Kaggle. The company is fictional, so read the method rather than the benchmarks. Team emails are made up for the security role.
