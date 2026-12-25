# Marketing campaigns and A/B test

Two campaigns in one report: an online ad tested on 588,000 people, and a bank that phoned 41,000 customers.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** The ad lifts conversions by 43%, but only for people who saw it 21 to 200 times. The bank did better by calling 12 times fewer people and choosing them well.

## What I found

- **The ad works.** 2.55% bought after the ad against 1.79% after a public notice (p < 0.001).
- **Two in three people saw it too rarely to matter.** Up to 20 views there is no clear effect.
- **A rollout would bring about 7,700 extra conversions per million people** (range 5,950 to 9,430), or 7,900 after balancing the two groups.
- **The bank's hit rate went from 7% to 44%.** Interest rates dropped at the same time, so better targeting is not the whole story.
- **A past yes is the best sign of another one,** at 5.6 times the odds. People over 65 and people reached on mobile also say yes more often.
- **Stopping after 3 calls saves 26.5% of calls and loses 12% of sales.** That suits broad lists, not good ones.

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | Both campaigns side by side |
| Ad result | The test result, by day and time |
| Exposure | Results by number of views |
| Rollout | What a wider launch would bring |
| Bank | Before and after the change in approach |
| Buyers | Who says yes |
| Call cap | When to stop calling |
| Lead score | Who to call first |
| Forecast | How well the score predicted sales after the change in approach |
| Explore | Decomposition tree for the bank sales |
| Data log | The cleaning rules |

Right-click a job group for its profile, or hover over a view band for a card.

![Ad result page](images/dashboard/02_ad_result.jpg)

![Buyers page](images/dashboard/05_buyers.jpg)

![Call cap page](images/dashboard/06_call_cap.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- The 588,000 ad viewers are grouped into a 2,513-row table that still adds back to every user, so rates stay exact and the file stays small.
- The bank file has no year column. I rebuilt it from the order of the rows.

**DAX and report features**

- Two-sample z-test, p-value and confidence interval in DAX (`NORM.S.DIST`), recalculated for whatever is selected.
- Sliders for rollout size, call cap and lead-score cut-off.
- Field parameter across eight customer groups.
- Calculation group for before and after the change in approach.
- Row-level security by channel team.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/Marketing Campaigns AB Test.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 30 seconds.

## Data

[Bank Marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing), UCI Machine Learning Repository (Moro, Cortez and Rita, 2014), and [Marketing A/B Testing](https://www.kaggle.com/datasets/faviovaz/marketing-ab-testing) on Kaggle. Team emails are made up for the security role.
