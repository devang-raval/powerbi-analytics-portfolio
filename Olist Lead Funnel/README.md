# Olist lead funnel

Olist is a Brazilian marketplace that signs up small shops to sell online. This report follows 8,000 marketing leads from first contact to signed seller, and then checks whether those sellers sold anything.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** Winning the deal is not the problem. 56% of the sellers Olist signs make no sale in their first 90 days, and 67 sellers bring in 81% of the 90-day sales.

## What I found

- **2017 conversion is a gap in the data.** Closed deals are only recorded from December 2017, so I left 2,002 older leads out of every rate. With them, conversion reads 10.5% instead of 13.0%.
- **The best leads have no source.** Unattributed leads convert at 21% against 12% for the rest, and make up 23% of wins.
- **Social brings volume, not deals.** It is the third biggest source and converts at 6.3%. Search is close to 15%.
- **Lead type tells you who will sell.** 64% of "Online Big" sellers go live within 90 days, against 27% of "Offline" ones. Sales rep and closing speed make no clear difference.
- **A simple lead score helps.** On April and May leads it had not seen, the Hot and Warm tiers were 44% of leads and 69% of wins.
- **Next 8 weeks:** about 2,270 leads, 286 wins and R$101k of 90-day sales (range R$67k to R$134k).

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Funnel, leads per month and a channel table |
| Channels | Conversion by channel with a 95% range, and each channel's share of leads, wins and sales |
| Landing pages | Traffic against conversion, page by page |
| Seller activation | How long the first sale takes, and which sellers get there |
| Lead scoring | How the score did on unseen leads, and what moves it |
| Forecast | Leads, wins and sales for 8 weeks, with a conversion slider |
| Data quality | The 18 cleaning rules and how many rows each touched |

Right-click a seller for a detail page, or hover over a channel for its card.

![Channels page](images/dashboard/02_channels.jpg)

![Seller activation page](images/dashboard/04_seller_activation.jpg)

![Lead scoring page](images/dashboard/05_lead_scoring.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Star schema with two facts (`fact_lead`, `fact_seller_sales`) and four dimensions, plus forecast and scoring tables.
- Each lead row also carries what happened after the win, so lead filters reach seller results without a two-way relationship. The won date is an inactive relationship, switched on with `USERELATIONSHIP`.

**DAX and report features**

- `TREATAS` passes the selected leads to the order table, so the date axis keeps meaning order date.
- Wilson 95% intervals written in DAX feed the error bars and colour each bar as above, below or unclear.
- Field parameter for the breakdown (channel, group, landing page, tier, weekday).
- Calculation group for prior month, change, rolling 4 weeks and year to date.
- What-if slider for conversion uplift.
- Row-level security so each rep sees their own deals.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/Olist Lead Funnel.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

The raw files are already in `data/raw`, so the tables can be rebuilt straight away with:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes under 5 seconds.

## Data

[Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist) and [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle, CC BY-NC-SA 4.0. The four raw files are in `data/raw`. Rep and landing page hashes are replaced with short codes, and the rep email addresses are made up for the security role.
