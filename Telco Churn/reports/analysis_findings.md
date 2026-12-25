# Telco churn: what I found

Every number here comes from `reports/analysis_stats.json`, which `step6_analysis.py` writes. If the pipeline is rerun and a number changes, this file is the thing to update.

**The short version:** a quarter of customers left, but they took almost a third of the revenue with them, because the ones who leave are paying more. Nearly all of it traces back to one decision the customer makes on day one: signing a month-to-month plan. Fiber is the second problem, and it isn't about price. A simple model finds two-thirds of leavers in the riskiest 30% of customers. That's good enough to run a call list from today.

---

## 1. Churn costs more than the headline rate suggests

1,869 of 7,043 customers churned (26.5%). On its own that sounds like "one in four". But leavers were paying **$74.44 a month on average against $61.27** for those who stayed, so they took **30.5% of monthly revenue** ($139k of $456k).

So the business shouldn't be tracking customer churn as its main number. It should be tracking revenue churn. They point the same way here, but revenue churn makes the problem look bigger, and it's the number finance will care about.

## 2. It's a contract problem first

| Contract | Customers | Churn rate |
|---|---|---|
| Month-to-month | 3,875 | 42.7% |
| One year | 1,473 | 11.3% |
| Two year | 1,695 | 2.8% |

The obvious objection is "month-to-month customers are just newer". That's partly true, so I split it by tenure. **Month-to-month customers churn more at every tenure.** New ones (0–6 months) leave 55% of the time. Even after four to six years, they still churn at 26%, which is worse than one-year customers do at any tenure.

![Contract x tenure](../images/analysis/a1_contract_tenure.png)

The survival curves show the same thing over time. **Half of month-to-month customers are gone by month 35.** One-year and two-year customers barely move for the first two years.

The first month matters a lot. **9.8% of month-to-month customers leave in month 1**, which is a third of everything they lose in year one. Whatever happens at onboarding (first bill, installation, setup) is worth looking at before anything fancy.

The survival model held up on customers it hadn't seen: it predicted 488 churners in a 25% holdout, and there were 503 (−3%).

![Survival curves](../images/analysis/a2_survival_curves.png)

## 3. Fiber customers leave, and it's not the price

Fiber customers churn at **41.9%, against 19.0% on DSL.** The easy explanation is price: fiber averages $91.50 a month against $58.10 for DSL.

But the data doesn't support that. **In the same $70–90 price band, fiber churns at 50.9% and DSL at 7.1%.** And in the regression, once contract, tenure and services are held constant, each extra $10 on the bill has no significant effect (odds ratio 0.91, p = 0.07), while fiber itself still triples the odds of leaving (3.1x).

So people aren't leaving fiber because it's expensive. They're leaving something about the fiber product: reliability, install experience, competitor offers in fiber areas. The data can't tell which. This is where I'd go and pull support tickets and outage logs.

It matters because **fiber customers are 69% of churners and 82% of the revenue lost to churn.**

Two other things looked like price effects and weren't:

- **Price changes over a customer's life** (the gap between total charges and tenure × current price) make no difference. Customers whose price went up churned at 28%, flat at 26%, down at 26%.
- **Senior citizens churn more (41.7% vs 23.6%)**, but 73% of them are on fiber against 38% of everyone else. After adjusting, being a senior still adds a little (1.27x), but fiber explains most of the gap.

## 4. What protects, and what doesn't

![Odds ratios](../images/analysis/a3_odds_ratios.png)

Reading the model, holding everything else constant:

- **Contracts protect the most:** a two-year contract cuts the odds of leaving to a quarter (0.25x), and one-year halves them (0.50x).
- **Each extra year of tenure** cuts the odds by about a third (0.69x).
- **Online security and tech support** each cut the odds by about a quarter (0.72x and 0.74x). **Online backup and device protection don't** (not significant).
- **Electronic check (1.38x), paperless billing (1.42x) and each streaming service (1.47x)** push customers out.

The add-on chart below is a good example of why the adjusted view matters. Raw churn falls in a neat staircase from 57% with no add-ons to 5% with all four. But only two of the four add-ons carry real weight once you control for everything else. The rest of the staircase is customers who buy more being more settled anyway. **If I were bundling, I'd bundle security and tech support, not all four.**

![Add-ons](../images/analysis/a4_addons.png)

Electronic check is similar. Raw churn on e-check is **45.3%** against 15–19% for every other method, and e-check users make up **57% of churners**. But adjusted, the effect drops to 1.38x, because e-check users are mostly new and on month-to-month. Pushing people to auto-pay is still worth doing; just don't expect it to cut churn by two-thirds.

**Gender makes no difference** (p = 0.49), so it's left out of the model and the dashboard.

## 5. The churn score is good enough to act on

I compared a logistic regression against gradient boosting on a 25% holdout. The **logistic regression won (AUC 0.85 vs 0.84)**, so I used it. It's also easier to explain, which matters when the retention team asks "why is this customer on my list?"

- **The top 10% by score churned 73% of the time**, 2.7x the average.
- **Calling the riskiest 30% reaches 67% of all churners.**

![Gains curve](../images/analysis/a5_gains_curve.png)

Every customer's score in the dashboard is out-of-fold: it came from a model that didn't see that customer in training. So the tiers can be checked against what happened:

| Risk tier | Customers | Actually churned | Share of all churners |
|---|---|---|---|
| High (score ≥ 0.50) | 1,471 | 67.0% | 52.8% |
| Medium (0.25–0.50) | 1,514 | 35.5% | 28.8% |
| Low | 4,058 | 8.5% | 18.5% |

## 6. What this means for revenue next year

If no new customers join and nothing changes, the 5,174 active customers' monthly bill goes **from $316,986 to about $269,600 a year from now: 15% less** (80% range $265.7k–$273.3k). That's about **$3.49m of revenue over the next 12 months.**

**65% of that drop comes from month-to-month customers**, who make up 43% of today's revenue.

![MRR forecast](../images/analysis/a6_mrr_forecast.png)

I crossed churn risk with expected 12-month value to turn the score into a to-do list for active customers:

| Action | Who | Customers | Monthly revenue |
|---|---|---|---|
| **Save now** | High risk, top-25% value | 155 | $15.1k |
| **Nurture cheaply** | High risk, standard value | 330 | $23.3k |
| **Protect** | Lower risk, top-25% value | 1,139 | $113.2k |
| **Maintain** | Everyone else | 3,550 | $165.4k |

The **155 "Save now" customers** are the ones worth a personal call. The 330 "Nurture" customers are worth saving, but through cheaper channels like email offers and auto-pay nudges.

## 7. What a contract-upgrade offer might be worth

The obvious lever is moving high-risk month-to-month customers onto a one-year contract. There are **484 of them, paying $38.3k a month.** If every one of them switched, the model expects **76 fewer leavers and about $6,000 a month of revenue kept.** That works out to a break-even of about **$12 a month off per customer who accepts.** Any discount above that costs more than it saves.

**The big caveat:** this is what the model expects if contract alone changed. People who choose long contracts are different in ways this data doesn't capture, so the real effect will almost certainly be smaller. I'd treat $6k a month as the ceiling and run it as a test on a random half of the list before rolling it out. The dashboard has an acceptance-rate slider so you can see the range.

## What I'd do with this

1. **Start a call list today** from the 155 "Save now" customers, and refresh it monthly.
2. **Look at the first month of month-to-month customers.** A third of their first-year losses happen there.
3. **Investigate fiber service quality** (tickets, outages, installs). It's the biggest driver that isn't a contract choice, and price doesn't explain it.
4. **Bundle security and tech support** into fiber plans rather than selling all four add-ons.
5. **Test the contract offer** with a control group, capped at about $12 a month off.

## Caveats

- **This is IBM's sample dataset, and it's fictional.** The methods carry over to real data; the specific numbers shouldn't be quoted as industry facts.
- **It's one snapshot with no dates.** I read the churn flag as "this customer's relationship ended at this tenure" (see DQ-05 in the data quality log). The survival model assumes customers who joined at different times behave alike.
- **The model shows association, not cause.** Section 7 especially is a sizing exercise, not a promise.

## Data quality notes

Six logged rules, in `data/processed/data_quality_log.csv`. Two that matter:

- **11 customers have a blank `TotalCharges`.** All 11 joined this month and haven't been billed yet. The common fix of converting with `errors='coerce'` and dropping missing values would delete the newest customers, the group most likely to churn. I set them to 0 instead.
- **The churn flag is documented as "left in the last month"**, which would mean 26.5% monthly churn, and that isn't believable. I read it as a lifetime outcome instead. That's the only reading consistent with the tenure pattern.
