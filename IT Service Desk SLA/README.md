# IT service desk SLA

24,437 tickets handled by an IT service desk between March and May 2016. The report shows why tickets miss their deadline, which new ones are likely to, and how much work is coming.

![Overview page](images/dashboard/01_overview.jpg)

**In short:** On-time fixes went from 34% to 76% once the desk settled after go-live. After that, tickets are late because they get passed around, not because the desk is busy.

## What I found

- **The first four weeks were a different desk.** The backlog peaked at 2,119 tickets and the worst week fixed only 4% on time.
- **Every handoff costs time.** Tickets never passed on are on time 88% of the time. After five or more it is 21%.
- **Ping-pong tickets are 9% of the work and 25% of the breaches.** Routing half of them right first time avoids about 343 breaches.
- **The most urgent tickets are the slowest.** Critical ones are on time 17% of the time and High 3%, so those targets need another look.
- **A score at opening finds 47% of breaches in the riskiest 20% of tickets.** The first group a ticket goes to matters most.
- **1 to 14 June:** about 3,310 tickets and 760 breaches. A model that knows the holidays has a 10% error, against 28% for "same as last week".

The full write-up, with the statistics behind each point, is in [reports/analysis_findings.md](reports/analysis_findings.md).

## The report

| Page | What it shows |
|---|---|
| Overview | On-time rate before and after the desk settled |
| Volume | When tickets arrive, the backlog and holidays |
| SLA drivers | On-time rate by any of eight factors |
| Handoffs | What passing a ticket on costs |
| Teams | Which groups run above or below average |
| Breach risk | Which new tickets to watch, with a score slider |
| Forecast | Tickets and breaches for the next two weeks |
| Explore | Decomposition tree |
| Data quality | The cleaning log |

Right-click a ticket for its full story, or hover over a team for its card.

![Handoffs page](images/dashboard/04_handoffs.jpg)

![Teams page](images/dashboard/05_teams.jpg)

![Breach risk page](images/dashboard/06_breach_risk.jpg)

More pages are in [images/dashboard](images/dashboard).

## How it is built

**Data preparation.** Python scripts in `src` check the raw files, clean them, add features, build the forecast and scores, and write the tables in `data/processed`. Every cleaning rule is logged with the number of rows it touched, and the log is a page in the report.

**Data model**

- One row per ticket, plus the event log with every update for the drill-through.
- `dim_group` plays two roles: the group that got the ticket first and the group that fixed it. Opened and resolved dates share one Date table.

**DAX and report features**

- `USERELATIONSHIP` switches between first and final group, and between opened and resolved date.
- The backlog takes the last day in the filter and is never added up.
- Sliders for the risk score and for better routing.
- Field parameter with eight breakdowns, and a calculation group for before and after go-live.
- Row-level security by team.

The queries are in [power_query.m](powerbi/power_query.m) and the core measures in [measures.dax](powerbi/measures.dax).

## Open or rebuild it

Open `powerbi/IT Service Desk SLA.pbix` in Power BI Desktop. The data is already inside. To refresh it, change the `DataFolder` parameter to your own `data/processed` folder (keep the `\` at the end).

To rebuild the tables, put the raw files in `data/raw` ([what to download](data/raw/README.md)) and run:

```bash
pip install -r ../requirements.txt
cd src
python run_pipeline.py
```

It takes about 30 seconds.

## Data

[Incident management process enriched event log](https://archive.ics.uci.edu/dataset/498/incident+management+process+enriched+event+log), UCI Machine Learning Repository, CC BY 4.0. Real, anonymised ServiceNow data. Team emails are made up for the security role.
