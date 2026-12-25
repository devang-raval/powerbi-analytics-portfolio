# India air quality: what I found

Every number here comes from `reports/analysis_stats.json`, which `step6_analysis.py` writes. If the pipeline is rerun and a number changes, this file is the thing to update.

**The short version:** in this dataset Ahmedabad looks like the most polluted city in India, worse than Delhi. It isn't. Its CO column is a copy of its NO column, and that one error drives its AQI. Once the AQI is recomputed properly, Ahmedabad drops from #1 to #9: a "Moderate" city with "Poor" winters and an October spike. Across India the patterns are seasonal and human. Winter air in the north is 4x dirtier than monsoon air, PM2.5 doubles the day after Diwali, and lockdown cut NO2 by about 44% in the median city. For forecasting, today's reading is the best guide to tomorrow, and a model only pays off a few days out.

---

## 1. Ahmedabad's AQI was wrong, and it changes the ranking

**94% of Ahmedabad's hourly CO readings are exactly equal to its NO readings.** No other city shows this in more than 0.3% of hours. NO is measured in µg/m³ and CO in mg/m³, so Ahmedabad's median CO reads 8.7 mg/m³ against 0.8 everywhere else, about 11x higher. The AQI takes the worst pollutant of the day, so the bogus CO sets Ahmedabad's AQI on 88% of days.

The published AQI (which also runs past the CPCB maximum of 500, up to 2,049) treats that as real.

| | As published | Recomputed (CPCB method, CO removed) |
|---|---|---|
| Ahmedabad days "Poor" or worse | 82% | 23% |
| Ahmedabad median AQI | 385 ("Very Poor") | 132 ("Moderate") |
| Ahmedabad's rank of 19 cities | #1 | #9 |

To check that CO is the whole story, I recomputed the AQI with the copied CO left in: 80% of days come out "Poor" or worse, almost exactly the published figure. So it's the CO, not a difference in method.

My recomputed AQI tracks the published one closely for every other city (correlation 0.95, typical gap 11 index points), so the method holds up.

**Why it matters:** anyone ranking cities, setting a target or writing a news story from this file would put Ahmedabad top. One check (does any column duplicate another?) catches it.

![Ahmedabad fix](../images/analysis/a1_ahmedabad_fix.png)

## 2. Ahmedabad's real pattern

With the error fixed, **PM2.5 drives the AQI on 60% of Ahmedabad's days**, followed by ozone and NO2 (13% and 12%).

The year has three phases:

- **October is the worst month** (median PM2.5 88). The monsoon has ended, the air goes still, and the festival season (Navratri, then Diwali) begins.
- **Winter and April stay high** (65–85). April's peak is probably dust: it's the hottest, driest stretch of the year.
- **The monsoon is clean.** September's median is 27, below the national 24-hour standard of 60.

Ahmedabad's swing between winter and monsoon is only 1.9x, against 4x for Delhi. Its problem is a high base all year, not a brutal winter.

**Two years are missing.** The PM2.5 monitor gave too little data in 2016–2017 (111 and 60 valid days), so 2015 can't be fairly compared with 2018–2019. A trend line through those years would be misleading. Ahmedabad also has a single monitoring station. Delhi has 38.

**A second instrument issue:** in mid-December 2019, Ahmedabad's NO2 and SO2 both fall by about 75% within a week (NO2 78 → 17), while PM2.5 doesn't move. That looks like a gas analyser being replaced or recalibrated, not cleaner air. I kept the readings but left them out of the lockdown comparison, which would otherwise straddle the step.

![Ahmedabad calendar](../images/analysis/a3_ahmedabad_calendar.png)

## 3. Seasons drive everything

Every city follows the same cycle: worst in winter, cleanest in the monsoon. **Delhi's winter PM2.5 is 4.0x its monsoon level**; its December median is 222, nearly 4x the national standard. Lucknow, Patna and Kolkata swing even more.

The south (Chennai, Bengaluru) has the same shape but at a level that rarely breaks the standard. Geography, meaning winter temperature inversions and still air over the Indo-Gangetic plain, matters more than any one city's policy.

Long pollution episodes (3+ consecutive "Poor" days) follow the same map. **Delhi spent 1,031 days in episodes**, Lucknow 837, Ahmedabad 205. The longest was **138 days in Lucknow**.

![Seasons](../images/analysis/a2_seasons.png)

## 4. Two natural experiments: lockdown and Diwali

**Lockdown (25 March – 31 May 2020).** Spring air is always cleaner than winter air, so comparing lockdown with January would overstate the effect. Instead I compared the change from early 2020 into lockdown with the same change in 2018 and 2019. In the median city, that's a net effect of:

- **NO2: −44%** (traffic; 9 of 12 cities down)
- **CO: −28%**
- **PM2.5: −26%** (significant across 14 cities, p = 0.03)
- **SO2: −7%** (industry and power plants kept running)
- **Ozone: +6%** (no fall at all)

Ozone not falling is expected. Less NO means less of the gas that normally destroys ozone. Ahmedabad's PM2.5 fell 44% net, more than the median city, and its ozone rose 60%.

**Diwali.** PM2.5 is **2.1x its normal level the day after Diwali** (median across 56 city-years) and still about 1.5x a week later. It rose in 80% of city-years. That spike is mostly firecrackers, and the policy lever is obvious.

![Lockdown](../images/analysis/a4_lockdown.png)
![Diwali](../images/analysis/a5_diwali.png)

A smaller signal: **NO2 is about 5% lower on Sundays** in the typical city (16 of 19 cities), up to 20% lower in Patna and Thiruvananthapuram. That's the weekday traffic signature, and it's much weaker in Ahmedabad (−3%).

![Sunday NO2](../images/analysis/a6_sunday_no2.png)

## 5. Air got cleaner before lockdown

**PM2.5 fell in 12 of 14 cities from 2018 to 2019** (median −10%). Ahmedabad fell 18%, Gurugram and Jaipur about 20%.

This matters for forecasting: a "normal year" built from 2018 data over-forecasts 2019–20 by about 13 µg/m³.

![Trend](../images/analysis/a8_trend_2018_2019.png)

## 6. Forecasting: know when a model is worth it

I forecast PM2.5 for the 9 cities with steady data, 1, 3 and 7 days ahead. The models were trained on Jan 2018 – Jun 2019 and tested on Jul 2019 – Mar 2020, stopping before lockdown.

| Days ahead | "Same as today" error | Best model's error | Model's gain |
|---|---|---|---|
| 1 | 15.2 | 14.9 | +2% |
| 3 | 25.0 | 22.3 | +11% |
| 7 | 29.0 | 25.6 | +12% |

**For tomorrow, nothing beats today's reading by much.** Air pollution is persistent, and without weather data (wind, rain, inversions) a model can't see what changes it overnight. By three to seven days out, today's reading has drifted, and knowing the season and the recent average starts to matter.

As an alert, a forecast above 90 µg/m³ (the line where PM2.5 alone makes the day "Poor") **catches 88% of next-day "Poor" PM2.5 days, and 81% of alerts are correct.** That's driven by the northern cities. Ahmedabad had only 15 such days in the test window, and the alert caught 6, so it isn't reliable for Ahmedabad on its own.

![Forecast skill](../images/analysis/a7_forecast_skill.png)

The dashboard also shows a **Jul–Dec 2020 "normal year" outlook** per city (the 2018–2019 range for each month). For Ahmedabad: around 43 in Jul–Aug, 31 in September, then back to 75–86 in Oct–Dec. Given the downward trend, that's more likely to be an upper bound.

## What I'd do with this

1. **Validate before ranking.** A one-line check for duplicated columns would have stopped the Ahmedabad error. Publish the check alongside any league table.
2. **For Ahmedabad, target October and the dry months**, and dust as well as traffic. Add monitors: one station can't represent a city of several million.
3. **Issue alerts 3–7 days ahead from a model**, but use today's reading for tomorrow. Adding weather data is the obvious next step.
4. **Diwali is the single biggest one-day lever** in the data.

## Caveats

- **City values are averages of whichever stations reported**, and the station count ranges from 1 (Ahmedabad) to 38 (Delhi).
- **The lockdown comparison is net of a seasonal baseline**, but 2020 had other differences too (weather, an earlier spring).
- **The AQI is recomputed from daily data**, so it can differ slightly from an official CPCB figure computed station by station.

## Data quality notes

Ten logged rules, in `data/processed/data_quality_log.csv`. The ones that matter:

- **Ahmedabad's CO is a copy of NO** (29,649 hours). Set to null.
- **The published AQI exceeds 500 on 543 days** (412 of them Ahmedabad's). Recomputed with the CPCB method and capped at 500.
- **66,088 hourly CO readings of exactly 0** (mostly Mumbai, Chennai, Amritsar). Instrument dropouts, set to null.
- **7,659 hours of stuck sensors** (the same value for 24+ hours). Set to null.
- **The Ahmedabad gas analyser step in December 2019.** Kept, but excluded where it would bias a before/after comparison.
- **The daily file is just the hourly average.** The daily table is rebuilt from cleaned hours rather than patching both copies.
