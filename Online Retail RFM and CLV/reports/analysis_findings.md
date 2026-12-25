# Which customers matter, which are slipping, and what they're worth

**Data:** a UK online gift-ware wholesaler. 1,067,371 invoice lines from Dec 2009 to Dec 2011 across two Excel sheets, about 5,850 identified customers in 43 countries.

**Where the numbers come from:** every figure below is in `reports/analysis_stats.json`, written by `src/step6_analysis.py`. Money is in £.

---

## The short version

This is a wholesale business with a very concentrated customer base:

- The **top 1% of customers bring in 31% of sales**, and the top 20% bring in 77%.
- Sales were **flat year on year (+1.9%)**.
- **38% of the year's sales land in September to November.**

The customer models hold up on months they never saw:

- The **CLV model** (predicted future customer value) forecast repeat purchases to within **2%** of what actually happened. A naive "same as last half-year" guess was out by 15%.
- The **activity labels** cleanly sort customers who come back (71%) from those who don't (20%).

Two things need attention:

- **829 valuable customers have gone quiet.** At their old rate they were worth about **£3.0m a year**.
- **13% of sales have no customer attached**, rising to about a quarter at Christmas, so the CRM can't follow up on any of it.

---

## 1. Getting from the raw file to a number you can report

![Reconciliation](../images/analysis/a1_revenue_reconciliation.png)

Summing the raw file gives **£19.29m**. The reportable merchandise net sales figure is **£18.93m**, and every pound in between is logged and reconciles exactly:

| Issue | Lines | Effect |
|---|---|---|
| **1–9 Dec 2010 appears in both Excel sheets** | 22,523 | +£377k double-counted. Removed one copy after checking they match exactly. |
| Exact duplicate lines (same item, quantity, price, minute) | 11,812 | £54k. Removed as double scans. This is a judgment call and is logged as one. |
| **Orders keyed and reversed within 24 hours** | 2,774 (1,387 pairs) | Nets to £0, but would add £351k to *both* sales and returns. That includes two bulk orders of £77k and £168k entered and cancelled the same day. Left in, those two customers would rank among the biggest buyers. |
| Postage, fees, gift vouchers, test codes | 5,972 | £77k, reported separately from merchandise |
| Bad-debt adjustments ("A" invoices) | 6 | −£148k, an accounting entry rather than a sale |
| **No customer ID** | 235,151 | 13% of sales. Kept in revenue as "Guest", left out of customer analysis. |

Smaller fixes, also logged:

- 3,345 lower-case stock codes, which would otherwise split one product into two.
- 599 products with several descriptions.
- 4,275 missing descriptions.
- Country codes such as EIRE and RSA.
- December 2011 stops on the 9th, so it's left out of every monthly trend.

## 2. A flat year, with an autumn that carries everything

![Monthly revenue](../images/analysis/a2_monthly_revenue_forecast.png)

| | |
|---|---|
| Net sales, Dec 2010 – Nov 2011 vs a year earlier | **+1.9%** |
| Sep–Nov share of the year | **38%** |
| November 2011 (peak month) | £1.43m |

**Forecast, Dec 2011 – May 2012: £3.73m** (80% range £3.39m–£4.06m).

I tested three methods on the last 6 months of history. The simplest won:

| Method | MAPE on the last 6 months |
|---|---|
| **Same month last year** | **7.0%** |
| Same month last year × recent growth | 10.9% |
| Trend model without seasonality | 20.4% |

When a business is flat and strongly seasonal, last year is the best guide. Adding a growth factor actually made the forecast worse. A trend model with no seasonality misses the November peak entirely, which costs it more than 20% error.

## 3. Concentration: a few customers carry the business

![RFM segments](../images/analysis/a4_rfm_segments.png)

- The **top 1% of customers (58)** account for **31%** of net sales.
- The **top 20%** account for **77%**.
- The typical customer has spent **£840** over two years, against a mean of **£2,796**. The average is a poor guide to a "normal" customer here.

Each customer was scored 1–5 on recency, frequency and spend (RFM) and placed in a segment:

| Segment | Share of customers | Share of net sales |
|---|---|---|
| Champions | 14% | **52%** |
| Loyal | 20% | **28%** |
| At Risk + Can't Lose Them | 14% | 9% |
| Lost + Hibernating | 26% | 4% |

**What this means:** keeping the 825 Champions matters more than any acquisition campaign. Losing even a handful of the top 58 accounts would show up in the annual numbers.

## 4. Monthly retention looks bad, but it's the wrong lens

![Cohort retention](../images/analysis/a3_cohort_retention.png)

Only **about 1 in 5 new customers (21%)** buys again the following month, and around 15% are active in any given month a year later. In a consumer business that would be alarming.

Over the full two years, though, **72% of customers ordered more than once.** Both are true because these are wholesale buyers who restock every few months, not every month. Judging them on next-month retention would condemn most good customers.

Two traps in the cohort chart:

- **The top row (Dec 2009) shows 35% retention.** That isn't a strong cohort; it's *everyone who was already a customer* when the data starts. It has to be excluded from any "new customer" comparison.
- **The Dec 2010 cohort is the weakest (9% next month).** They're Christmas one-off buyers.

## 5. Customer lifetime value: tested on months it never saw

I wrote the two standard customer-value models from the original papers, using scipy rather than a black-box package:

- **BG/NBD:** how often a customer will buy again, and whether they're still active.
- **Gamma-Gamma:** how much they'll spend per order.

They were fitted on data up to 10 Jun 2011, then asked to predict the next 26 weeks.

![CLV validation](../images/analysis/a5_clv_validation.png)

| | BG/NBD + Gamma-Gamma | Naive: repeat last 26 weeks |
|---|---|---|
| Total purchases predicted vs actual | **7,590 vs 7,735 (−2%)** | 6,553 (−15%) |
| Value predicted vs actual | £3.63m vs £4.32m (−16%) | £3.11m (−28%) |
| How well it ranks customers (Spearman ρ) | **0.63** | 0.57 |
| Share of actual value held by the top 10% it predicts | **63%** | 62% |
| Error per customer (purchases) | 1.04 | 1.00 |

How to read that:

- **Where it's strong:** total purchases, and ranking customers by value. It's accurate at every frequency level in the chart above.
- **Where it isn't:** for any one customer it's no better than the naive guess. That's normal for this kind of model.
- **Why value is under-predicted:** the 26 weeks tested run into the September–November peak, and the model has no seasonality built in.

**Next 12 months from existing customers: £8.2m predicted.** The top 10% of customers hold 57% of it.

## 6. Who's still active? Model plus common sense

The BG/NBD model gives every customer a probability of still being active, but here it's **too optimistic about irregular wholesale buyers.** Customers silent for over a year still average a 57% chance of being "alive".

So the activity label uses the model first, then a recency cap: a repeat buyer quiet for over a year, or for more than 3x their own usual gap between orders, can't be "Active". I checked both versions by labelling customers in June 2011 and seeing who bought by December:

![Activity validation](../images/analysis/a6_activity_validation.png)

| Label (as of June 2011) | Customers | Bought again in next 26 weeks |
|---|---|---|
| **Active** | 2,689 | **71%** |
| Slipping | 464 | 43% |
| **Likely churned** | 181 | **20%** |
| New (one order so far) | 278 | 47% |
| Lapsed one-time buyer | 1,330 | 22% |

With the cap, three times as many customers get flagged as "Likely churned" (181 vs 57), and the Active group gets purer (71% vs 68%). Even "Likely churned" customers come back 20% of the time, so a win-back campaign is worth running.

## 7. The at-risk list: £3m a year of customers going quiet

**829 customers** sit in At Risk or Can't Lose Them. They used to buy often and haven't recently.

- While active, they spent about **£3.0m a year** between them.
- The CLV model, which already expects them to drift away, values them at only £329k over the next 12 months.
- **Winning back 20% of that run-rate is about £600k a year.** The dashboard's win-back slider recalculates this.

## 8. International customers buy bigger

| | UK | International |
|---|---|---|
| Customers | 5,334 | 517 (9%) |
| Share of sales | 85% | 15% |
| Median order value | £299 | **£422** (Mann-Whitney p < 0.001) |
| Median customer lifetime spend | £814 | **£1,080** |

There are fewer international accounts, but each one is worth more. That's an argument for growing that side of the business.

## 9. Guests: a quarter of Christmas sales with no name attached

**13% of sales** have no customer ID, which means no recency, no CLV and no follow-up. The share jumps to **22% in November and 27% in December 2010**: Christmas shoppers buying once as guests.

**What this means:** capturing an email at checkout in Q4 is the cheapest way to grow the customer base.

## 10. When and what they buy

![Timing](../images/analysis/a7_when_customers_buy.png)

**When:**
- Weekdays during the day.
- Essentially **no Saturday trading** (30 invoices out of about 40,000).
- Sunday is open in the afternoon only, and carries 9% of sales.
- Thursday is the biggest day, with 21%.

**What:**
- **1,040 products (22% of the range) make 80% of sales.** These are class A in the ABC split.
- Overall returns are **1.9%** of sales, but **88 products** return more than 5% of their sales value. White Cherry Lights loses 35%, and the Fairy Cake Flannel 26%. Those listings deserve a closer look.

---

## Recommendations

1. **Protect the Champions.** 14% of customers bring in 52% of sales. Give them account management, not marketing emails.
2. **Run a win-back on the 829 at-risk customers,** ordered by their old run-rate. 20% success is about £600k a year.
3. **Judge customers by their own reorder rhythm, not monthly retention.** Use the activity status labels rather than calendar-month churn.
4. **Capture customer details from Q4 guest buyers.** A quarter of Christmas sales currently disappears from the CRM.
5. **Grow international accounts.** Their orders are 41% larger.
6. **Review the 88 high-return products,** starting with lighting and textiles.
7. **Plan stock and cash for the September–November peak,** using the seasonal forecast.

## Limitations

- **Two years of data** means one full seasonal cycle to learn from, plus one to test on.
- **CLV models assume no seasonality** and treat purchase timing and order size as independent. The correlation between frequency and spend here is 0.13, which is acceptable.
- **No costs or margins,** so "value" means sales, not profit.
- **The Dec 2009 cohort is left-censored:** customer histories before the data starts aren't visible, so customers who'd been buying for years appear as "first purchase Dec 2009".
