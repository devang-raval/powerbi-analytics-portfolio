# Online retail: customer segments and lifetime value

Two years of invoices from a UK online gift wholesaler with 5,851 customers. The report groups customers by how they buy, estimates what each is worth over the next year, and shows who is going quiet.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** 14% of customers (the Champions) bring in 52% of sales. 829 regular buyers have gone quiet, and winning back a fifth of them is worth about £600k a year.

## What I found

- **The raw file overstates sales.** Its two sheets overlap by nine days, and 1,387 orders were typed in and then reversed. Net sales are £18.93m, not £19.29m.
- **Monthly retention is the wrong yardstick here.** About 1 in 5 new customers return the next month, but 72% come back at some point.
- **The value model holds up.** On 26 weeks it had not seen, it was 2% low on purchases. A simple guess was 15% low.
- **Activity labels were checked too.** 71% of customers marked Active bought again, against 20% of those marked Likely churned.
- **13% of sales have no customer ID,** and more at Christmas.
- **The simplest forecast won.** Same month last year had a 7% error. December 2011 to May 2012 should bring about £3.7m.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Net sales, orders and returns, and where growth came from |
| Customer segments | RFM segments and the recency-frequency grid, with a switch for other groupings |
| Customer value | Predicted value per customer and the top customers |
| Retention | Cohorts, customer status and a win-back slider |
| Products | ABC classes, best sellers and returns |
| Geography & timing | Sales outside the UK, and the busiest hours |
| Forecast | The next six months, and how each method did |
| Data quality | The 15 cleaning rules and the money each one touched |

Right-click a customer for a detail page.

![Customer segments page](images/dashboard/02_customer_segments.jpg)

![Customer value page](images/dashboard/03_customer_value.jpg)

![Retention page](images/dashboard/04_retention.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Invoice header and invoice line tables, so product filters can still count customers and orders.
- Sales with no customer ID go to a "Guest" customer. Revenue stays complete and customer measures leave it out.

**DAX and report features**

- Field parameter that regroups the page by segment, status, value tier, market or cohort.
- Win-back slider: `SUMX` over at-risk customers and what they used to spend a year.
- Cohort matrix with retention weighted across cohorts.
- Top N customers, and the share held by the top 20%.
- Calculation group for time comparison.
- Row-level security by sales team, on both invoices and customers.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/Online Retail RFM and CLV.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 2 minutes, mostly reading the Excel file.

## Data

[Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository, CC BY 4.0. Sales-team emails are made up for the security role.
