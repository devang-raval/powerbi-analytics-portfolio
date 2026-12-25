# USAID supply chain shipments

7,030 shipments of HIV medicines and test kits to 43 countries, 2006 to 2015. The report covers late deliveries, freight cost and two ways to cut it.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** Lateness is mostly a warehouse problem and comes in waves. On freight, merging small shipments saves more than moving air cargo to sea.

## What I found

- **16% of warehouse shipments ran late, against 7% sent direct.** The worst month was May 2011, at 76%.
- **The direct figures look too good.** 87% land on the exact scheduled day, which suggests the schedule was filled in afterwards.
- **A fifth of the goods look free to ship.** Their freight is recorded on another line ("See DN-304"). I traced those back to the shipment.
- **Air looks 6 times dearer than sea per kg. Like for like it is 1.65 times,** because air loads are small.
- **Merging 20% of shipments in pairs saves about $3.9m.** Moving 20% of air freight to sea saves $3.4m and adds about 79 days.
- **Next 12 months:** about 884 deliveries (range 801 to 968).

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Value shipped by country, region and mode |
| Delivery | Late shipments by route, month and country |
| Vendors | Late rate per vendor with a 95% range |
| Freight | Cost against weight, by mode |
| Savings | Two sliders for cutting the freight bill |
| Forecast | Deliveries and value for the next 12 months |
| Late risk | A risk score at booking, and its limits |
| Explore | Decomposition tree |
| Compare | Any grouping, against what its routes and modes would predict |
| Data quality | The cleaning log |

Right-click a country for its profile, or hover over the map for a card.

![Delivery page](images/dashboard/02_delivery.jpg)

![Freight page](images/dashboard/04_freight.jpg)

![Savings page](images/dashboard/05_savings.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Shipment header and line tables. Freight belongs to the shipment and is split across lines by value, so both levels add up to the same total.
- Two date roles: scheduled date is active, delivered date is used through `USERELATIONSHIP`.

**DAX and report features**

- Expected late rate for each country from its own mix of routes and modes, using `SUMMARIZE` and `REMOVEFILTERS`.
- Sliders for moving air to sea and for merging shipments.
- Field parameter, `RANKX` rankings and a time comparison calculation group.
- Row-level security by region desk.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/USAID Supply Chain.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 12 seconds.

## Data

USAID **Supply Chain Shipment Pricing Data** (SCMS delivery history, 2006-2015), also shared on Kaggle. The region-desk emails are made up for the security role.
