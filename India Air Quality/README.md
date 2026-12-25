# India air quality, with a focus on Ahmedabad

Air readings for 26 Indian cities, 2015 to July 2020. The published data ranks Ahmedabad as the most polluted city in India, and this report checks whether that holds up.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** It isn't. 94% of Ahmedabad's CO readings are a copy of its NO column. With the AQI worked out again, the city moves from 1st to 9th of 19.

## What I found

- **One bad column did it.** "Poor or worse" days in Ahmedabad fall from 82% to 23% after the fix. The next biggest change is Delhi, down 8 points.
- **Delhi has the worst air.** 57% of its days are Poor or worse.
- **October and November are Ahmedabad's worst months.** The monsoon is clean, and PM2.5 is the main problem on 6 days in 10.
- **Lockdown cut NO2 by 44% and PM2.5 by 26%** in the middle city, after taking out the usual spring change. Ozone rose slightly.
- **PM2.5 doubles the day after Diwali.** The spike shows up in 80% of city-years.
- **For tomorrow, today's reading is as good as a model.** The model helps at 3 to 7 days. The next-day alert catches 88% of bad days.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Map, AQI bands and main pollutant |
| Ahmedabad fix | Published against corrected AQI |
| Seasons | Ahmedabad by month and hour |
| Pollutants | Any pollutant, across cities and seasons |
| Events | Lockdown and Diwali |
| Forecast | PM2.5 at 1, 3 and 7 days ahead |
| Episodes | Long spells of bad air, and what a cut would do |
| Explore | Decomposition tree |
| Data quality | The cleaning log |

Right-click a city for its profile, or hover over the map for a card.

![Ahmedabad fix page](images/dashboard/02_ahmedabad_fix.jpg)

![Seasons page](images/dashboard/03_seasons.jpg)

![Events page](images/dashboard/05_events.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- One row per city and day, rebuilt from 708,000 hourly readings with the official CPCB method.
- One forecast table holds all three horizons, driven by a single button.

**DAX and report features**

- `RANKX` ranks cities on both the published and the corrected AQI.
- Field parameter made of measures, to switch the pollutant.
- 7-day rolling average with `DATESINPERIOD`, and year on year.
- Sliders for a PM2.5 limit and for cutting PM2.5 by a percentage.
- AQI colours come from a table, so every page uses the same scale.
- Row-level security by region.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/India Air Quality.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 30 seconds.

## Data

[Air Quality Data in India (2015-2020)](https://www.kaggle.com/datasets/rohanrao/air-quality-data-in-india) by Vopani on Kaggle, from the Central Pollution Control Board. AQI bands follow the CPCB National Air Quality Index (2014). Region emails are made up for the security role.
