# What drives Rossmann store sales, and what the next six weeks look like

**Data:** 1,115 Rossmann drugstores in Germany, daily sales from Jan 2013 to Jul 2015 (1.02 million store-days), store attributes, and the planned promo and opening calendar for 1 Aug – 17 Sep 2015.

**Sources and units:**
- Every number below comes from `reports/analysis_stats.json`, written by `src/step6_analysis.py`.
- Sales are shown in € (the dataset doesn't state a currency; Rossmann reports in euros).
- Differences are only called real when a statistical test or a placebo comparison backs them.

---

## The short version

1. **One data trap changes the story.** Summing the raw file says 2014 sales fell 5.3%. Like-for-like they *grew* 2.8%. The difference is 180 stores that are simply missing for six months.
2. **Promotions are the biggest lever a store controls.** The typical store sells 39% more on a promo day, but the lift ranges from 25% to 55% across stores. That's the case for targeting promos rather than running them everywhere.
3. **Promo2, the long-running coupon programme, shows no measurable lift** inside the stores that run it.
4. **A competitor opening nearby costs a typical store about 7% of sales.** Within roughly 2 km it's about 14%. Competitor *distance* on its own says nothing, which is why this needs an event study.
5. **The forecast beats the analyst's best baseline by 14%** on the last six weeks of history. It projects €241.7m for Aug to mid-Sep 2015, up 2.8% like-for-like.

---

## 1. The data trap: 180 stores vanish for six months

![Gap stores](../images/analysis/a1_gap_store_artifact.png)

180 stores have no rows at all from 1 July to 31 December 2014. They were closed for refurbishment, so these aren't zero-sales days; the stores simply aren't in the file for that stretch.

| | Raw total, as loaded | Like-for-like (934 stores with full history) |
|---|---|---|
| H2 2014 vs H2 2013 | **−16.4%** | −1.5% |
| Full-year 2014 vs 2013 | **−5.3%** | **+2.8%** |

Anyone running `SUM(Sales)` by year would report a bad 2014 that didn't happen.

**What I did:**
- Flagged the 180 stores (`is_gap_store`).
- Built every period comparison on like-for-like stores.
- Showed raw and like-for-like growth on the report's Data notes page, so the gap stays visible.
- Did **not** fill the gap with zeros or estimates. Inventing six months of data for 16% of the chain would be worse than leaving it out.

## 2. Promotions: big, but very uneven by store

![Weekday x promo](../images/analysis/a2_weekday_promo.png)

Promos run Monday to Friday, every other week. Promo days are 45% of open days but **53% of sales**. Raw averages overstate the effect, because promo weeks also fall on busier weekdays and before Christmas.

So I measured each store's lift against its own non-promo weekdays, with December, holiday days and the days around closures excluded:

| | Median store | 10th percentile | 90th percentile |
|---|---|---|---|
| Sales lift on a promo day | **+39%** | +25% | +55% |
| … from more customers | +20% | | |
| … from bigger baskets | +15% | | |

![Promo decomposition](../images/analysis/a3_promo_lift_decomposition.png)

About 56% of the lift comes from extra shoppers and the rest from bigger baskets, so promos both pull people in and get them to spend more once they're inside.

The spread is what matters:
- **Type B stores** (the 17 large stores, some open Sundays) lift only **14%**. They're destination stores and don't need the promo to draw a crowd.
- **Type D stores** lift **42%**.

Each store is labelled **High / Medium / Low promo responder** (thirds of the chain). The dashboard's promo planner shows that 5 extra promo days across the chain would add about **€13.3m**, and **42% of that comes from the High-responder third**. Targeting promos beats spreading them evenly.

## 3. Promo2 looks harmful across stores, and does almost nothing within them

571 stores are enrolled in Promo2, a coupon campaign that restarts in set months.

| Comparison | Result |
|---|---|
| Enrolled vs not enrolled (across stores) | enrolled stores sell **11% less** per day |
| Same store, Promo2 months vs other months | **−1%** (Wilcoxon p < 0.001; real but tiny) |

The across-store gap is a **selection effect**. Weaker stores were put into the programme; the programme didn't make them weaker. Within those same stores, active months barely differ from inactive ones.

**What this means:** Promo2 isn't producing a measurable sales lift. Without cost data I can't call it a loss, but it's the first programme I'd ask to see costed.

## 4. Competition: distance means nothing, an opening means a lot

Store sales are **unrelated** to how far away the nearest competitor is (Spearman ρ = −0.03, p = 0.35). Competitors open where demand already is, so busy stores often have a competitor close by.

The right test is what happens to a store **when a competitor opens**. For each of 160 openings during the data window I compared the store's sales relative to the chain in the 8 weeks before against weeks 5–12 after. Weeks 1–4 are skipped as a ramp-up period. I ran the identical calculation 400 times on stores where nothing happened, at random dates, to measure normal noise.

![Competitor event study](../images/analysis/a6_competitor_event_study.png)

| | Median sales change vs chain |
|---|---|
| Stores where nothing happened (placebo) | +0.5% |
| **Stores where a competitor opened** | **−6.8%** (Mann-Whitney p < 0.001) |
| … competitor within 2.3 km (closer half) | **−13.7%** |
| … competitor further away | −3.7% |

54% of openings pushed the store below the bottom 5% of normal noise. **87 stores** are labelled as hurt by a competitor, 55 of them by more than 10%. At their current sales rate that's roughly **€26m a year** at risk. That figure is an order of magnitude only: current daily sales × measured loss × 300 trading days.

**What this means:** when a competitor is confirmed to open within about 2 km, the store should get a defence plan (local promo, staffing, assortment review) *before* the opening, not after the numbers drop.

## 5. Calendar effects worth planning for

- **December:** sales per open day are **+26%** on the rest of the year. The days before Christmas run at **1.9x** an average autumn day.
- **Reopening bounce:** after an unusual closure (refurbishment, local holiday), stores sell **40% more on day one** and stay 20–30% above normal for about a week. Reopenings need extra stock and staff, not a normal rota.

![Reopening](../images/analysis/a5_reopening_bounce.png)

## 6. The forecast: 6 weeks, 856 stores, store by store

One gradient-boosted model learns from all stores together. Store identity comes in through features built only from the training window:

- the store's weekday pattern
- its average sales and customers
- its own promo lift

The other inputs are the promo and Promo2 calendars, holidays and school holidays, days to and from closures, competitor timing and distance, and day-of-year effects.

**Backtest:** trained up to 19 June 2015, then tested on the last 6 weeks, the same length as the real forecast.

| Model | RMSPE | WAPE | Bias |
|---|---|---|---|
| **Gradient boosting (global)** | **11.7%** | **8.5%** | −1.0% |
| Store × weekday × promo median, last 3 months | 13.8% | 9.9% | +0.8% |
| Store × weekday average, all history | 23.6% | 18.0% | −0.5% |

![Backtest examples](../images/analysis/a7_backtest_examples.png)

That's **14% less error** than a well-built baseline. The baseline is genuinely good, because store × weekday × promo already captures most of the pattern. The model earns its keep on holiday proximity, reopenings and the day-of-month cycle.

By store type, error is lowest for Type B (10.7% RMSPE) and Type D (10.9%). The biggest drivers are the store's own weekday pattern, then promo, then day of month.

**Forecast, 1 Aug – 17 Sep 2015:** **€241.7m** across 856 stores (80% range €211m–€277m). For stores with complete history, that's **+2.8%** on the same days of 2014, in line with the +3.2% like-for-like trend for Jan–Jul.

![Forecast](../images/analysis/a8_forecast.png)

The 80% range is the sum of the daily bands, so it's wider than a true range for the six-week total. Read it as conservative.

Every store also carries a **forecast reliability** label from its own backtest error:

| Reliability | Stores |
|---|---|
| Reliable (under 6% error) | 124 |
| Fair (6–12%) | 883 |
| Volatile (over 12%) | 108 |

Volatile stores should get a human review before their forecast goes into staffing plans.

## 7. Store growth

Comparing H1 2015 with H1 2014 on open days:

| Growth tier | Stores |
|---|---|
| Growing (more than +5%) | 410 |
| Stable | 631 |
| Declining (worse than −5%) | 74 |

The median store grew 3.5%. Declining stores are worth checking against the competitor-impact label; some of them are explained right there.

---

## Recommendations

1. **Report like-for-like by default.** Raw totals mislead by up to 16% in any period touching late 2014.
2. **Target promotions by store response.** The High-responder third delivers 42% of the extra sales from extra promo days.
3. **Cost out Promo2.** Inside the stores that run it, it shows no measurable lift.
4. **Set up a competitor early-warning list.** A new competitor within about 2 km means roughly 14% lost sales unless the store responds.
5. **Plan for reopenings and the pre-Christmas run** as their own peaks.
6. **Use the store-level forecast with its reliability label.** Automate the reliable stores; review the volatile ones.

## Limitations

- **No store locations, sizes or costs** in the data. Profitability, including whether Promo2 pays for itself, can't be judged.
- **Competitor event study:** it assumes nothing else changed at the store in the same window. The placebo shows how big normal noise is, but can't rule out a coincidence at a single store.
- **Promo lift:** it compares promo weeks with the store's own non-promo weeks. If promos pull sales forward from the following week, the true net lift is a bit lower.
- **Forecast:** no feature for weather or local events. It can't see what isn't in the calendar.
