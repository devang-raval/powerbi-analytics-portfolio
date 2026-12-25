# AdventureWorks sales vs target: what I found

Most numbers here come from `reports/analysis_stats.json`, which `step6_analysis.py` writes. The corrected target numbers come from `reports/target_check.json`, which `target_check.py` writes. If either is rerun and a number changes, this file is the thing to update.

**The short version:** AdventureWorks is growing fast. Reseller sales were up 70% in FY2019 and another 28% in FY2020 to date. It looks like it's failing, but that comes from six targets that seem to have an extra zero. With those fixed, sales beat the company target every year.

The reps' own quotas are a separate problem. Added together they come to about 2.3 to 2.5 times the company target, and they barely follow what each rep sold the year before. So a rep's attainment mostly measures how stretched the quota was.

The bigger problem is margin. **The business keeps 1.3 cents of every dollar.** Bikes are 83% of revenue and lose money, and 75 of the 125 bikes are priced below their own standard cost before any discount. On top of that, a third of revenue is booked outside the territory the rep is mapped to, which matters for how the dashboard's security has to work.

---

## 1. Growing fast, and ahead of target

| Fiscal year (Jul–Jun) | Sales | Company target, zeros fixed | Attainment | As recorded |
|---|---|---|---|---|
| FY2018 | $16.4M | $16.1M | 102% | same |
| FY2019 | $28.0M | $24.6M | 114% | same |
| FY2020 (June forecast) | ≈ $36.4M | $33.0M | ≈ 110% | $60.0M, ≈ 61% |
| FY2021 (forecast) | ≈ $43.1M (80% range $38.0M–$48.1M) | $36.3M | ≈ 119% (105%–133%) | $66.0M, ≈ 65% |

**Six monthly targets look like typing mistakes.** Each is about ten times its neighbours:

| Whose target | Month | Recorded | Without the extra zero |
|---|---|---|---|
| Company (Brian Welcker) | Sep 2019 | $30.0M | $3.0M |
| Company (Brian Welcker) | Sep 2020 | $33.0M | $3.3M |
| Company (Brian Welcker) | Sep 2021 | $36.5M | $3.65M |
| Shu Ito | Aug 2019 | $9.0M | $0.9M |
| Shu Ito | Aug 2020 | $10.0M | $1.0M |
| Shu Ito | Aug 2021 | $11.0M | $1.1M |

In a typical month, sales come in at 1.09x the company target. September 2019 comes in at 0.14x as recorded and 1.38x once the zero is removed. That supports a typing mistake, but it doesn't prove one. **Whoever set the targets should confirm it.** The raw and processed files still hold the recorded values. Only the report applies the fix, and its Targets and Forecast pages have a switch to go back to the recorded values.

The forecast that drives the FY2020 and FY2021 rows:

- **Model:** a linear trend plus the quarterly ordering rhythm. Resellers order about every 92 days, so the middle month of each quarter averages 1.76x the first month.
- **Testing:** I ran it from four different starting points, each forecasting the following 12 months. It was off by 21% on average with essentially no bias (+0.2%).
- **Simpler options were biased.** "Same month last year" under-forecast by 24% because the business grew. Holt-Winters missed by 30%. Scaling last year by recent growth over-forecast by 58%, because FY2019's 70% jump didn't repeat.

![Forecast](../images/analysis/a1_sales_forecast.png)
![Target vs actual, extra zeros removed](../images/analysis/a2b_target_vs_actual_fixed.png)

## 2. Attainment mostly measures the target

FY2020 to May: **3 reps are on or above target, 3 are near, and 8 are below.** The corrected targets don't change that.

**The quotas don't add up to the company target.** Together they come to 2.36x, 2.46x, 2.28x and 2.44x the company target for FY2018 to FY2021. The company can beat its target while most reps miss theirs.

Compare each rep's target with what they sold the year before:

- **Targets barely follow last year's sales** (Spearman correlation −0.12 across 22 rep-years, which is no better than chance).
- **In FY2020 the bigger the stretch, the lower the attainment** (rho −0.85 across 12 reps).
  - Jillian Carson's target was 0.7x her previous year, and she's at 109%.
  - Pamela Ansman-Wolfe's target was 17x her previous year, and she's at 10%.
  - Shu Ito's target was 3.5x his previous year once the zero is fixed, and he's at 30%. As recorded it was 6.9x and 15%.
- **Overall, rep targets were set at 3.5x the previous year's sales in FY2019 and 2.6x in FY2020.**

So a leaderboard ranked on attainment mostly ranks the target-setting. **I'd judge reps on sales growth and margin** and reset their quotas so they add up to the company target. The dashboard's *Target Scale* slider shows how the picture changes with realistic targets.

Projected FY2021 attainment, using each rep's share of the company forecast, ranges from **11% (Pamela Ansman-Wolfe) to 96% (Jillian Carson)** for sales reps. Managers are lower still: Stephen Jiang is at 2%, with a $29M personal target and almost no direct sales.

![Target realism, extra zeros removed](../images/analysis/a3b_target_realism_fixed.png)

## 3. The business keeps 1.3% of what it sells

| Category | Share of sales | Gross margin |
|---|---|---|
| Bikes | 83% | **−0.7%** |
| Components | 14% | +8.9% |
| Clothing | 2% | +14.3% |
| Accessories | 1% | +34.9% |

**$77.5M of sales produced $1.0M of gross margin.** Bikes lose money overall, and Road Bikes (−3.7%) and Touring Bikes (−9.9%) lose the most. Jerseys lose 21%.

**Margin disappeared when touring bikes arrived.** It held near 4% until June 2019, then dropped to about zero from July 2019, the month touring bikes first appear in the sales. By year it was 0.8% in FY2018, 4.3% in FY2019 and −1.0% in FY2020 to May.

**This is mostly pricing, not discounting.**

- **Discounts make it worse, but they aren't the main cause.** 95% of lines are sold at full price, yet 35% of full-price lines are still below cost. Lines discounted 10–25% are below cost two-thirds of the time, and every line discounted over 25% is. Those deepest discounts lost $1.0M on $1.2M of sales. The worst month, June 2018 (−41%), was a mountain bike clearance.
- **The price list itself is the problem.** 75 of 125 bikes, and 104 products in total, have a highest-ever selling price below their standard cost. Those products are 49% of all revenue.

Line cost equals quantity × standard cost on 99.4% of lines, so this isn't a costing artefact. Either the price list is out of date, or standard costs are overstated. **Either way, someone needs to look at it before chasing volume.**

The *Price Increase* slider sizes the fix: a 5% price rise with volume held would take margin from 1.3% to about 6.0%.

![Margin](../images/analysis/a4_margin_by_category.png)
![Discounts](../images/analysis/a5_discounts.png)

## 4. Resellers: concentrated, and some have gone quiet

**The top 20% of resellers bring 67% of sales.** Resellers order like clockwork, typically every 92 days. So I labelled each one against its own rhythm, as of 31 May 2020:

- **Active: 449**
- **Overdue: 16** (silent for more than 1.5x their usual gap)
- **Dormant: 167** (180+ days)
- **Never ordered: 69** (they're in the reseller list but have no sales)

**19 of the top-tier (A) resellers have gone quiet**, worth about **$4.9M a year** at their old pace. All quiet resellers together were worth about $10.6M a year. Some last ordered in 2018, so treat this as what they used to spend, not what a phone call will bring back. That's the first call list for account managers, ahead of chasing new resellers.

![Resellers](../images/analysis/a6_resellers.png)

## 5. A third of sales are outside the rep's mapped regions

**32% of revenue is booked in a territory the rep isn't mapped to:**

- **Jae Pak:** mapped to France and the UK, but 100% of his sales are in Canada.
- **Jillian Carson:** 70% outside her mapped regions.
- **José Saraiva:** 62% outside.

Either the mapping table is stale or reps sell across borders. **That changes how row-level security has to be built.** The standard AdventureWorks pattern (rep → mapped regions → those regions' sales) would show Jae Pak none of his own $8.1M. So the model has a combined role: own sales *or* mapped regions. The build guide shows all three roles side by side.

![Territory](../images/analysis/a7_territory_mapping.png)

## What I'd do with this

1. **Confirm the six targets with whoever set them**, then bring rep quotas in line with the company target. Until that's done, measure reps on growth and margin.
2. **Review the price list for the 104 loss-at-list products**, starting with road and touring bikes. A 5% increase is worth about 4.7 points of margin if volume holds.
3. **Call the 19 quiet A-list resellers** (they used to spend about $4.9M a year).
4. **Fix the territory mapping table**, and use the combined RLS role until it's fixed.

## Caveats

- **AdventureWorks is Microsoft's sample company.** Its targets and costs are synthetic, so the patterns are real in this data but not industry benchmarks.
- **The target fix is a judgement, not a fact.** It rests on six values being ten times their neighbours. If the recorded targets are right, FY2020 is at about 61% and FY2021 at about 65%.
- **The forecast is a trend model on 35 months.** It can't know about anything outside the data, such as the 2020 pandemic.
- **Rep forecasts assume each rep keeps their last-12-month share.**

## Data quality notes

Eleven logged rules, in `data/processed/data_quality_log.csv`. The ones that matter:

- **The files are tab-separated, despite the .csv extension.** Money is `$` text and dates are long text ("Friday, August 25, 2017"). Load them as-is and Power BI types everything as text.
- **Targets use EmployeeID and sales use EmployeeKey.** Mapped through the salesperson table.
- **Six targets look ten times too big** (section 1). This was found after the pipeline was written, so it isn't one of the eleven logged rules. `src/target_check.py` lists the rows and recalculates everything that depends on them.
- **Targets run 19 months past the last sale.** Attainment uses only months with actuals.
- **The Director's target is company-level**, so it's kept out of rep attainment.
- **32% of revenue is outside the rep's mapped territory.** This drives the RLS design.
- **36% of lines are sold below cost.** Verified as real, not a data error.
