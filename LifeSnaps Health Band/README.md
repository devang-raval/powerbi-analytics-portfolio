# LifeSnaps health band study

71 volunteers in Europe wore a Fitbit for a health study between May 2021 and January 2022. The report asks which days of data can be trusted, who keeps wearing the band, and what sleep and heart rate say about how people feel.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** On 3 days in 10 the watch sat in a drawer, and the app still logged calories. A new study should plan for 77% of the days, not the 91% seen in week 1.

## What I found

- **Zero wear does not look like zero.** Unworn days still show about 1,600 calories and 24 hours of sitting, so I used heart-rate minutes to find them.
- **Wear drops from 91% in week 1 to 64% in week 8,** the same way in summer and winter.
- **Planning on week 1 overstates the data by 21%.** To get 100 people's worth of data for 8 weeks, recruit about 131.
- **A normal resting heart rate runs from 47 to 78.** 87% of the variation is between people, so a raised reading only means something against your own usual.
- **People feel a short night more than the watch shows it.** They are 8.5 points more likely to say they are tired, and their heart rate moves by half a beat.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Wear, steps and sleep in one place |
| Wear | Which days count, with a slider for the rule |
| Who stays | Wear by week, age and survey answers |
| Activity | Steps by hour and day |
| Trends | Any health measure by week, day, age and more |
| Sleep | What a short night does |
| Heart | Resting heart rate, person by person |
| People | One participant at a time |
| Fading | Who is about to stop wearing it |
| Planning | How many people a new study needs |
| Explore | Decomposition tree |
| Data log | The cleaning rules |

Right-click a participant for their card, or hover for a summary.

![Wear page](images/dashboard/02_wear.jpg)

![Sleep page](images/dashboard/05_sleep.jpg)

![Planning page](images/dashboard/07_planning.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- Two time axes: a calendar, and a study day that starts on each person's own first day.
- Health columns are blank on days the band was not worn, so averages are not pulled down.

**DAX and report features**

- Slider for how many hours of wear make a day count. Everything on the page follows it.
- Sliders for study size and length on the Planning page.
- Field parameter for the health measure, and a calculation group for previous week, change and rolling 7 days.
- Row-level security: participants see themselves, coordinators see their own group. No original IDs in the model.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/LifeSnaps Health Band.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 15 seconds.

## Data

LifeSnaps, from the EU RAIS project ([doi:10.1038/s41597-022-01764-x](https://doi.org/10.1038/s41597-022-01764-x)), Zenodo record 6826682, CC BY 4.0. Yfantidou, S. et al. *LifeSnaps, a 4-month multi-modal dataset capturing unobtrusive snapshots of our lives in the wild.* Scientific Data 9, 663 (2022). Coordinator emails are made up for the security role.
