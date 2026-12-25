# Power BI Analytics Portfolio

Eleven Power BI reports built on public data by Devang Raval. Each one starts from the raw files and ends with a report someone can use to make a decision: cleaned data, a star schema, DAX measures, a forecast, and pages that say what the numbers mean.

Each project folder has the `.pbix` file, the Power Query and DAX code, the Python that prepares the data, and a written summary of what I found. The Rossmann project has no `.pbix` or data tables, because its data comes from a Kaggle competition.

## The reports

<table>
<tr>
<td width="50%" valign="top"><a href="Olist%20Lead%20Funnel"><img src="Olist%20Lead%20Funnel/images/dashboard/01_overview.jpg" alt="Olist Lead Funnel overview page"></a><br><b><a href="Olist%20Lead%20Funnel">Olist Lead Funnel</a></b><br>Do signed sellers go on to sell?</td>
<td width="50%" valign="top"><a href="Olist%20Ecommerce%20Operations"><img src="Olist%20Ecommerce%20Operations/images/dashboard/01_overview.jpg" alt="Olist Ecommerce Operations overview page"></a><br><b><a href="Olist%20Ecommerce%20Operations">Olist Ecommerce Operations</a></b><br>Where do late deliveries and bad reviews come from?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="Rossmann%20Store%20Sales"><img src="Rossmann%20Store%20Sales/images/dashboard/01_overview.jpg" alt="Rossmann Store Sales overview page"></a><br><b><a href="Rossmann%20Store%20Sales">Rossmann Store Sales</a></b><br>What moves store sales, and what comes next?</td>
<td width="50%" valign="top"><a href="Online%20Retail%20RFM%20and%20CLV"><img src="Online%20Retail%20RFM%20and%20CLV/images/dashboard/01_overview.jpg" alt="Online Retail RFM and CLV overview page"></a><br><b><a href="Online%20Retail%20RFM%20and%20CLV">Online Retail RFM and CLV</a></b><br>Which customers matter, and who is leaving?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="Telco%20Churn"><img src="Telco%20Churn/images/dashboard/01_overview.jpg" alt="Telco Churn overview page"></a><br><b><a href="Telco%20Churn">Telco Churn</a></b><br>Who leaves, and what does it cost?</td>
<td width="50%" valign="top"><a href="USAID%20Supply%20Chain"><img src="USAID%20Supply%20Chain/images/dashboard/01_overview.jpg" alt="USAID Supply Chain overview page"></a><br><b><a href="USAID%20Supply%20Chain">USAID Supply Chain</a></b><br>Why are medicines late, and how can freight cost less?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="IT%20Service%20Desk%20SLA"><img src="IT%20Service%20Desk%20SLA/images/dashboard/01_overview.jpg" alt="IT Service Desk SLA overview page"></a><br><b><a href="IT%20Service%20Desk%20SLA">IT Service Desk SLA</a></b><br>Why do tickets miss their deadline?</td>
<td width="50%" valign="top"><a href="India%20Air%20Quality"><img src="India%20Air%20Quality/images/dashboard/01_overview.jpg" alt="India Air Quality overview page"></a><br><b><a href="India%20Air%20Quality">India Air Quality</a></b><br>Is Ahmedabad really the worst city?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="Marketing%20Campaigns%20AB%20Test"><img src="Marketing%20Campaigns%20AB%20Test/images/dashboard/01_overview.jpg" alt="Marketing Campaigns AB Test overview page"></a><br><b><a href="Marketing%20Campaigns%20AB%20Test">Marketing Campaigns AB Test</a></b><br>Does the ad work, and who should the bank call?</td>
<td width="50%" valign="top"><a href="AdventureWorks%20Sales%20Targets"><img src="AdventureWorks%20Sales%20Targets/images/dashboard/01_overview.jpg" alt="AdventureWorks Sales Targets overview page"></a><br><b><a href="AdventureWorks%20Sales%20Targets">AdventureWorks Sales Targets</a></b><br>Are we on target, and are we making money?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="LifeSnaps%20Health%20Band"><img src="LifeSnaps%20Health%20Band/images/dashboard/01_overview.jpg" alt="LifeSnaps Health Band overview page"></a><br><b><a href="LifeSnaps%20Health%20Band">LifeSnaps Health Band</a></b><br>Which wearable data can you trust?</td>
<td width="50%"></td>
</tr>
</table>

| Project | Main finding | Pages |
|---|---|---|
| [Olist Lead Funnel](Olist%20Lead%20Funnel) | 56% of signed sellers make no sale in 90 days | 7 |
| [Olist Ecommerce Operations](Olist%20Ecommerce%20Operations) | 8.5% of orders are late or never arrive, mostly because of the carrier | 9 |
| [Rossmann Store Sales](Rossmann%20Store%20Sales) | A promo day adds 39% in a typical store | 8 |
| [Online Retail RFM and CLV](Online%20Retail%20RFM%20and%20CLV) | 14% of customers bring 52% of sales | 8 |
| [Telco Churn](Telco%20Churn) | 26.5% of customers left with 30.5% of revenue | 9 |
| [USAID Supply Chain](USAID%20Supply%20Chain) | Merging small shipments saves more than switching from air to sea | 10 |
| [IT Service Desk SLA](IT%20Service%20Desk%20SLA) | Late tickets come from handoffs, not workload | 9 |
| [India Air Quality](India%20Air%20Quality) | Ahmedabad only ranks first because of a copied column | 9 |
| [Marketing Campaigns AB Test](Marketing%20Campaigns%20AB%20Test) | The ad lifts sales 43%, but only after 20 views | 11 |
| [AdventureWorks Sales Targets](AdventureWorks%20Sales%20Targets) | Sales are ahead of target, but only $1.29 of every $100 is kept | 11 |
| [LifeSnaps Health Band](LifeSnaps%20Health%20Band) | On 3 days in 10 the watch was not worn, yet calories were logged | 12 |

## How a report is built

```mermaid
flowchart LR
    A[Raw files] --> B[Check and clean<br>Python]
    B --> C[Star schema<br>CSV tables]
    C --> D[Power Query<br>types and parameter]
    D --> E[Data model<br>relationships]
    E --> F[DAX<br>measures]
    F --> G[Report pages]
    G -. compare totals .-> B
```

1. **Understand the data.** I check columns, keys, dates and gaps before anything else. This step changed the answer more than once: 180 Rossmann stores have no data for half of 2014, two Excel sheets overlap in the retail file, and one column in the air quality data is a copy of another.
2. **Clean it and keep a log.** Every rule records what was found, what was done and how many rows it touched. The log is a page in each report.
3. **Shape a star schema.** Facts at one clear level each, with shared dimensions for date, customer, store and so on.
4. **Load with Power Query.** One `DataFolder` parameter and one small function load every table, with data types set explicitly so dates read the same on any computer.
5. **Write the measures.** Base measures first, then ratios, comparisons and what-ifs on top of them. They live in one `_Measures` table.
6. **Design the pages.** One question per page, a title and subtitle on each, and a short note where a number needs context. Detail sits in drill-through pages and hover cards.
7. **Check it.** Report totals are compared with the Python output, and forecasts and scores are tested on data they have not seen.

## Power BI techniques used

| Technique | Example |
|---|---|
| What-if sliders | [Shorter delivery promise](Olist%20Ecommerce%20Operations), [win-back rate](Online%20Retail%20RFM%20and%20CLV), [price rise](AdventureWorks%20Sales%20Targets) |
| Field parameters | [Eight churn drivers in one chart](Telco%20Churn) |
| Calculation groups | [Before and after go-live, for any measure](IT%20Service%20Desk%20SLA) |
| Role-playing dimensions with `USERELATIONSHIP` | [First and final support group](IT%20Service%20Desk%20SLA) |
| Virtual relationships with `TREATAS` | [Lead filters on order data](Olist%20Lead%20Funnel) |
| Statistics in DAX | [Z-test and p-value for any selection](Marketing%20Campaigns%20AB%20Test) |
| Header and line facts | [Freight per shipment, products per line](USAID%20Supply%20Chain) |
| Row-level security | [Three roles compared](AdventureWorks%20Sales%20Targets) |
| Drill-through and hover pages | [Ticket story and team card](IT%20Service%20Desk%20SLA) |
| Forecast with a range | [856 stores, 6 weeks ahead](Rossmann%20Store%20Sales) |

One measure as an example. It answers "if we promised delivery N days sooner, how many orders would be late?" from each order's own days early or late, so it follows every filter on the page:

```dax
Late % if Promise Tightened =
VAR _n = [Promise Tightening Value]
VAR _lateDelivered =
    CALCULATE (
        [Orders (Window)],
        fact_order[delivery_outcome] IN { "On time", "Late" },
        FILTER ( VALUES ( fact_order[days_vs_promise] ), fact_order[days_vs_promise] + _n > 0 )
    )
RETURN
    DIVIDE ( _lateDelivered + [Never Delivered], [Delivery-Scored Orders] )
```

![Promise date page](Olist%20Ecommerce%20Operations/images/dashboard/04_promise_date.jpg)

## Open a report

You need a recent version of Power BI Desktop. The data is saved inside each `.pbix`, so the reports open without any setup. Rossmann is the exception: its README explains how to rebuild it. To refresh one, go to **Transform data > Edit parameters** and point `DataFolder` at that project's `data/processed` folder.

To rebuild the tables from the raw data (Python 3.12 or later):

```bash
pip install -r requirements.txt
cd "Olist Lead Funnel/src"
python run_pipeline.py
```

The Olist lead funnel files are included. For the other projects, the README in `data/raw` says what to download.

## Folder layout

```
Project name/
├── README.md           question, findings and report pages
├── data/
│   ├── raw/            source files, or where to get them
│   └── processed/      tables loaded into Power BI
├── images/
│   ├── dashboard/      report pages
│   └── analysis/       charts from the analysis
├── powerbi/            .pbix, Power Query and DAX
├── reports/            findings, data profile and statistics
└── src/                Python steps, 1 to 7
```

## Tools

Power BI Desktop, Power Query (M), DAX, and Python with pandas, NumPy, SciPy, statsmodels, scikit-learn and matplotlib.

## Data

All datasets are public. Each project README names its source. Sign-in emails used for row-level security are made up or come from Microsoft's sample data.
