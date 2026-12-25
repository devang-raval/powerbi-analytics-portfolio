# Where late deliveries and bad reviews come from

**Data:** about 97,900 Olist orders (Jan 2017 to 19 Aug 2018), with items, payments, reviews, customers, sellers and 1 million geolocation points.
**Numbers:** every figure below is taken from `reports/analysis_stats.json`, which `src/step6_analysis.py` writes.
**Significance:** differences are only called real if they pass a chi-square or Mann-Whitney test at the 5% level.

---

## The short version

**8.5% of orders arrive late or never arrive.** That's the number to manage. The usual "late %" counts delivered orders only, so it reads 6.8%: it drops the 1,700 orders that never showed up, which are the worst experiences in the data.

Lateness matters because it's the single biggest driver of bad reviews:

- Late orders average **2.2 stars**, against **4.3** for on-time ones.
- They're 8% of orders but **39% of 1–2 star reviews**.

Three things stand out about where the lateness comes from:

1. **It arrives in shocks, not as a steady drip.** Black Friday, then the strike months of early 2018.
2. **It mostly happens with the carrier, not the seller.** 72% of late orders were handed over on time.
3. **The delivery promise is padded by ~12 days, and it needs that padding.** It can't simply be cut; the long tail behind it is what needs fixing.

---

## 1. "Late %" depends on what you count

| Definition | Rate |
|---|---|
| Late, among orders that were delivered | 6.8% |
| **Late or never delivered** (used everywhere in this project) | **8.5%** |

1,700 orders were still "shipped" or "processing" when the data was extracted, and almost all were already past their promised date. Leaving them out flatters every month, and flatters recent months most, since those orders had the least time to show up as delivered (rule DQ-05 in the data quality log).

A second trap: from 22 August 2018, daily orders fall from about 250 to single digits. That isn't a collapse in demand; the extract was taken before late orders were loaded. I cut the analysis window at 19 August (DQ-01). Without that cut, the last week of the trend line shows a fake 70% drop.

## 2. Lateness comes in shocks

![Monthly late rate](../images/analysis/a1_monthly_late_rate.png)

Most months sit at 5–8%. Three don't:

- **November 2017: 14%.** That's Black Friday, when weekly orders doubled.
- **February 2018: 15%.**
- **March 2018: 21%,** so one order in five arrived late.

The customers say why. 108 review comments mention a *greve* (strike), mostly the Correios postal strikes and the May 2018 truckers' strike. 57 of those mentions are on May 2018 orders alone. Order volume itself dropped to about 950 a week in late May, half its normal level.

**What this means:** steady-state carrier management won't move the average much. What's missing is a surge playbook: lengthening promises automatically and warning customers when a strike or peak is coming, instead of absorbing a month of 1–2 star reviews.

## 3. Reviews hold up until the promised date, then collapse

![Review vs delivery](../images/analysis/a2_review_vs_delivery.png)

| Arrived | Avg review | 1–2 star share |
|---|---|---|
| 10+ days early | 4.3 | 9% |
| 1–9 days early | 4.2 | 10% |
| On the promised day | 4.0 | 12% |
| 1–3 days late | 3.3 | 32% |
| 4–7 days late | 2.1 | 68% |
| 8+ days late or never | 1.7–1.8 | 76–80% |

Two things jump out:

- **Arriving very early buys almost nothing.** 10+ days early scores 4.3, against 4.2 for 1–9 days early.
- **Missing the date by under a week costs two full stars.** Customers judge against the promise, not against the actual number of days.

Late orders average 2.17 stars against 4.29 on time (Mann-Whitney p < 0.001). If late orders had reviewed like on-time ones, there would have been roughly **4,500 fewer 1–2 star reviews**.

## 4. Late orders lose their time with the carrier, not the seller

![Where time goes](../images/analysis/a3_where_time_goes.png)

| | Seller handling (median days) | Carrier transit (median days) |
|---|---|---|
| On-time orders | 2.2 | 7.0 |
| Late orders | 3.5 | 26.2 |

Late orders spend an extra 19 days with the carrier and only one extra day with the seller.

Sellers still matter at the margin. When a seller misses Olist's shipping deadline (9% of orders), the order runs late 21% of the time, against 5.5% when they ship on time. But **72% of late orders were handed to the carrier on time**, so policing sellers would address barely a quarter of the problem.

Lateness also isn't a few bad sellers. The busiest 5% of sellers have 56% of late orders, but they also have 50% of all orders. Late orders track volume, so cutting off a handful of sellers wouldn't fix it.

## 5. Geography: the Northeast, and Rio

![State late rate](../images/analysis/a5_state_late_rate.png)

| Region | Late or never delivered |
|---|---|
| **Northeast** | **15.2%** |
| North | 10.4% |
| Center-West | 8.3% |
| Southeast | 7.8% |
| South | 7.2% |

The worst states are Alagoas (24%) and Maranhão (20%).

The more useful finding is **Rio de Janeiro: 14.7% late on 12,500 orders.** That's 1,838 late orders, the second-largest pile after São Paulo, which has 2,417 late orders on three times the volume. Rio is a few hundred km from most sellers, so distance doesn't explain it.

The opposite also holds. The remote North (Amazonas, Rondônia, Amapá, Acre) is late only 4–5% of the time, because Olist already gives those routes long promises. **Lateness measures how well the promise fits the route, not how far the parcel travels.**

## 6. The 12-day buffer is doing real work

![Promise padding](../images/analysis/a6_promise_padding.png)

Delivered orders typically arrive **12 days before** the promised date, and 64% arrive 10+ days early. It's tempting to say "cut the promise; early delivery isn't earning extra stars anyway."

The data says that would backfire:

| Promise cut by | Late or never delivered |
|---|---|
| 0 days (today) | 8.5% |
| 3 days | 12.7% |
| 5 days | 16.3% |
| 7 days | 22.2% |

Even São Paulo-to-São Paulo, the fastest and most common route (32% of orders), behaves the same way:

- Median delivery is 6.7 days against a 17-day promise.
- The slowest 5% of those orders take 18+ days.
- Cutting the promise by 5 days would push that route from 6% to 16% late.

**What this means:** the buffer exists because delivery times have a long tail. Cut the tail first (carrier performance on the slowest routes); then the promise can come down safely. The dashboard's what-if slider recalculates this for any state, category or month.

## 7. What 1–2 star reviews are actually about

![Negative review topics](../images/analysis/a7_negative_review_topics.png)

I tagged the 10,758 commented 1–2 star reviews with keyword rules written for Portuguese:

- **Delivery** (not received, late): 39%
- **Product** (wrong or missing item, damaged, poor quality): 25%
- **Seller or support**: 12%
- **No topic matched**: 35%

The labels hold up against the order data. Orders tagged "Not received" really were late or undelivered 62% of the time, against 12% for all commented orders. Orders tagged "Wrong or missing item" were late only 5% of the time, so that complaint really is about fulfilment, not shipping.

**"Wrong or missing item" (17%) is the second lever.** It's a picking and packing accuracy problem, separate from carriers, and it's in Olist's own warehouse partners' hands.

## 8. Some categories disappoint even when on time

![Category negative on time](../images/analysis/a8_category_on_time_negative.png)

Looking only at orders delivered on time, which removes delivery as a cause:

- **Office Furniture:** 18% of reviews are 1–2 stars.
- **Bed Bath Table**, the biggest category: 12%.
- **Furniture Decor** and **Computers Accessories:** about 11%.
- **Stationery:** 6%.

The differences are real (χ² p < 0.001). These are product or listing-accuracy problems for category managers, and no delivery fix will touch them.

## 9. Repeat purchase is low, and lateness isn't why

Only 4.4% of first-time customers ordered again. A late first order lowers that to 3.8% from 4.5%, a difference that's barely significant (p = 0.049). Retention is low across the board, so lateness isn't the reason customers don't return.

## 10. Late-risk model: flag orders at checkout

![Late risk](../images/analysis/a10_late_risk_validation.png)

A gradient-boosted model scores each order at approval, using only what's known then: route, promised days, freight, weight, category, and the seller's late history from *earlier* orders only. I trained it on orders up to March 2018 and tested it on April–August 2018 orders it had never seen.

- **AUC 0.67.** That's useful, not magic; delivery shocks like strikes can't be seen at checkout.
- **High-risk orders ran late 18.7% of the time,** against 5.7% on average (3.3x).
- High + Medium tiers were 29% of test orders and **caught 52% of late ones.**
- The strongest signals were **promised days** (long promises are rarely broken), **customer state** and **category**.

**Use:** for High-tier orders, upgrade the carrier service or set expectations up front. A proactive "your order may take longer" message costs far less than a 1-star review.

## 11. Forecast: about 1,900 orders a week

![Forecast](../images/analysis/a9_order_forecast.png)

Each series (all orders plus the top 8 categories and "other") was given three candidate models, scored on the last 8 weeks of data it hadn't seen:

- **Holt damped trend** won 9 of the 10 series. Only Telephony went to the simpler "repeat last week" model.
- Total orders: **≈1,916 a week, about 23,000 over the next 12 weeks** (80% range 15,100–30,900).
- Holdout error was 20% WAPE on weekly totals. Weekly orders genuinely swing ±30% (strikes, holidays, Black Friday), so the wide band reflects the data, not a weak model.
- Black Friday 2017 was capped before fitting. With only about 85 weeks of history there's no second Black Friday to learn the pattern from, so the coming one needs a manual uplift rather than being left to the model.

---

## Recommendations

1. **Report "late or never delivered", not just "late."** The 1,700 missing orders are the worst experiences in the data.
2. **Build a surge playbook for peaks and strikes:** longer promises on the fly, plus proactive customer messages. That's where lateness comes from.
3. **Work on the slow tail of carrier transit, starting with Rio and the Northeast.** Only once the tail shrinks can the 12-day promise buffer come down safely.
4. **Add a pick-and-pack accuracy KPI.** Wrong or missing items drive 17% of 1–2 star reviews.
5. **Hand category managers the on-time-but-unhappy list**, starting with Office Furniture and Bed Bath Table.
6. **Use the late-risk score at checkout** for carrier upgrades or proactive messaging on High-tier orders.

## Limitations

- Carrier identity isn't in the data, so "carrier transit" can't be broken down by carrier.
- Topic rules are keyword-based. They agree well with the order data, but 35% of negative comments matched no topic. A Portuguese language model would label more of them.
- Repeat purchase is measured over at most 20 months, and Olist's real repeat rate may be understated if customers used different accounts.
- Strike explanations come from what customers wrote, not from an external event calendar.
