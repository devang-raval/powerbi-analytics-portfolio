# AdventureWorks sales against target

Three years of reseller sales from a bike maker, July 2017 to May 2020. The report compares sales with targets, shows where the profit goes, and works out who should see which numbers.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** Sales are up 28% and ahead of target, but the company keeps $1.29 of every $100 it sells.

## What I found

- **Six targets look ten times too big.** September 2019 is $30m among months of $1.5m to $4m. Read as $3m, the year is at 112% of target instead of 59%. The report can show both.
- **The quotas are the problem, not the reps.** Together they add up to 2.3 times the company target, and only 3 of 14 reps are on track.
- **104 products cost more to make than they sell for,** and they bring in half of all sales. Road bikes lose the most.
- **19 top resellers have gone quiet.** They used to spend $4.9m a year.
- **32% of sales are booked outside the rep's mapped regions.** Security by region would hide every sale Jae Pak made.
- **FY2021 should land near $43m,** about 19% above target.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Sales against target, and profit by month |
| Growth | Growth, seasonality and mix, by country, category or reseller type |
| Targets | Each rep against quota, with the targets as recorded or fixed |
| Forecast | Where the year should land |
| Margin | What each product line adds or takes away |
| Prices | Products priced below cost, with a price slider |
| Resellers | Who has stopped ordering |
| Territory | Who sells where, and three ways to set up security |
| Compare | Any grouping, by sales and margin |
| Explore | Decomposition tree |
| Data log | The cleaning rules |

Right-click a rep for a scorecard, or hover for a card.

![Targets page](images/dashboard/02_targets.jpg)

![Margin page](images/dashboard/04_margin.jpg)

![Territory page](images/dashboard/07_territory.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Order lines and monthly targets are kept at their own level and share Date and Salesperson.
- A bridge table links reps to regions. A second copy of the salesperson table is used only for security, which keeps the filter paths clear.

**DAX and report features**

- Fiscal year to date (July to June), same period last year and rolling 12 months.
- Year landing: actual sales plus forecast for the months left.
- Switch between recorded and corrected targets, plus sliders for price and target size.
- Three row-level security roles: own sales, mapped regions, and both. The Territory page shows what each one hides.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/AdventureWorks Sales Targets.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
python target_check.py      # the corrected-target figures
```

It takes about 15 seconds.

## Data

The AdventureWorks DW 2022 reseller sales files behind Microsoft's Power BI "Sales Analysis" sample. AdventureWorks is a fictional company, and the sign-ins are the sample's own.
