# Marketing campaigns & A/B test: what I found

Every number here comes from `reports/analysis_stats.json`, which `step6_analysis.py` writes. If the pipeline is rerun and a number changes, this file is the thing to update.

Two marketing questions, two datasets:

- **Part A, an online ad A/B test:** 588k users. Does the ad beat a public service announcement (PSA) shown in the same slots?
- **Part B, a Portuguese bank's phone campaigns:** 41k customers called, 2008–2010. Who should we call, and how many times?

**The short version:** the ad works, a 43% lift with no real doubt about it. But all of that lift comes from the third of users who saw it 21–200 times, so frequency is the lever, not reach. At the bank, the biggest win was a change of strategy the data shows clearly: calling 12x fewer people, chosen better, took the hit rate from 7% to 44%. Beyond the third call, each extra call buys very little. A lead score built on the old strategy still ranks the new lists, but it gets the level wrong until it's re-levelled on a few recent months.

---

## Part A: the ad test

### 1. The ad works

| | Users | Converted | Rate |
|---|---|---|---|
| Ad | 564,577 | 14,423 | 2.55% |
| PSA (control) | 23,524 | 420 | 1.79% |

That's **+43% relative, +0.77 percentage points**, with p < 0.001. The Bayesian probability that the ad is better is effectively 100%. Over the test, that's **about 4,340 conversions the ad created** that wouldn't have happened with the PSA.

Two checks before believing it:

- **The control is only 4% of users.** That's a design choice, not an error, but it limits what the test can see. The smallest lift it could reliably detect is about 14%, so a 43% lift is well clear of that. Smaller effects in single segments are not.
- **The two groups weren't perfectly balanced.** Their busiest-ad-day mix differs by up to 2.6 percentage points (Thursday-heavy control, weekend-heavy ad group). So I re-weighted the control to the ad group's exact day × exposure mix. **The lift holds at +45%** (95% range +0.62 to +0.96 points).

**Rollout forecast:** if the ad replaced the PSA for 1 million users, that's about **7,900 extra conversions** (95% range 6,200–9,600).

![A/B headline](../images/analysis/a1_ab_headline.png)

### 2. It only works with enough exposure

| Impressions seen | Share of ad users | Ad vs PSA |
|---|---|---|
| 1–20 | 66% | no difference (all four bands not significant) |
| 21–50 | | +34% |
| 51–100 | | **+101%** (11.6% vs 5.8%) |
| 101–200 | | +66% |
| 21–200 combined | 33% | **all of the extra conversions** |
| 200+ | | +0%: saturated |

This is the most useful finding in Part A. **Two-thirds of users never saw the ad often enough for it to matter**, and past about 200 impressions it stops adding anything.

The budget question isn't "how many people" but "how often". Capping frequency at about 200 and shifting impressions from the over-exposed to the under-exposed should beat simply buying more reach.

One caution: exposure isn't randomised. People who see more ads are also more active online. But both groups had the same exposure pattern (median 13 vs 12 impressions), so the *difference* between ad and PSA within each band is still a fair comparison.

![Exposure](../images/analysis/a2_ab_exposure.png)

### 3. Day matters less than it looks

The lift is significant on 5 of 7 days. Tuesday is the biggest (+111%). Thursday (+7%) and Sunday (+20%) aren't significant.

I wouldn't schedule around this yet. The control has only about 3,000 users per day, so these intervals are wide, and testing seven days at once means one will look extreme by chance. It's worth a follow-up test with a bigger control, not a decision today. The DAX on the dashboard shows the p-value for whatever slice is selected, which makes this caveat hard to miss.

![By day](../images/analysis/a3_ab_by_day.png)

---

## Part B: the bank's phone campaigns

### 4. The strategy change is the story

| | Customers called per month | Subscribed | Subscriptions per month |
|---|---|---|---|
| May 2008 – May 2009 ("mass calling") | 3,621 | 6.7% | 243 |
| Jun 2009 – Nov 2010 ("targeted") | 310 | 44.5% | 138 |

From mid-2009 the bank **called 12x fewer people, and the hit rate went from 7% to 44%.** Total monthly subscriptions fell by 43%, but the cost per sale almost certainly fell much further.

Interest rates fell at the same time (3-month Euribor from about 5% to under 1%), and the monthly hit rate tracks rates closely (correlation −0.68). So the economy probably helped. But the change in who was called is too abrupt to be just rates.

Whether 138 cheap sales a month beats 243 expensive ones is a cost question. The data can't answer it, but the dashboard lets you put the two side by side.

![Timeline](../images/analysis/a4_bank_timeline.png)

### 5. Who says yes

Holding everything else constant, these move the odds most:

- **A "yes" in a previous campaign: 5.6x the odds.** The single best lead.
- **Age 65+: 2.2x**; students and retirees 1.4x, on top of their age band.
- **Reached on mobile rather than landline: 1.4x.**
- **Each extra call in this campaign: 0.94x.** Persistence has a cost.
- **Each extra point of Euribor: 0.67x.** Deposits sell better when rates are low.
- **"Default status unknown": 0.64x.** Customers who won't say are less likely to buy.

A previous "no" looks like a good sign in the raw numbers: 14% subscribe, against 9% of people never contacted. But after adjusting it's a negative (0.66x). Those customers were mostly called in the low-rate, targeted period. That's a good example of why the adjusted view matters.

![Drivers](../images/analysis/a6_drivers.png)

### 6. How many times to call

| Call number | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Subscribed on this call | 5.6% | 5.1% | 4.4% | 3.3% | 2.4% | 2.2% | 1.6% | 1.0% |

**Every extra call converts less.** In the mass-calling period, a cap of 3 calls per customer would have saved **28% of all calls and lost 16% of sales** (80% range 15–17%). With better-targeted lists the trade-off is gentler: 10% of calls saved, 8% of sales lost.

Put another way, past the third call it took about **71 extra calls to win one extra sale** in the mass-calling period, but only **about 5** with the targeted lists. So a cap makes sense for broad lists and not for well-chosen ones.

The dashboard slider shows the trade-off for any cap and any segment.

![Call returns](../images/analysis/a5_call_returns.png)

### 7. A lead score that survives a strategy change

**I left out call length.** It's the strongest predictor in this dataset (subscribers' median call is 449 seconds against 164; calls under 2 minutes convert 1%). But it's only known after the call has happened, so a model using it is useless for deciding whom to call.

I trained on the mass-calling period and tested on the targeted period, a genuinely different world.

| Model | Out-of-time AUC |
|---|---|
| Logistic regression, customer data only (selected) | 0.66 |
| Gradient boosting, customer data only | 0.64 |
| Logistic regression, customer + economy | 0.64 |
| Gradient boosting, customer + economy | 0.62 |

The score still ranks the new lists: **the top 30% holds 43% of subscribers.** Two lessons:

- **The usual random 5-fold check would have said 0.74.** That's too rosy, because it mixes the two periods.
- **Adding the economic indicators didn't help out of time.** They mostly let the model memorise which period a call came from.

Out of fold, the **"Hot" tier is 3% of calls, converts at 66% and holds 19% of all subscribers.**

![Lead gains](../images/analysis/a7_lead_gains.png)

### 8. Forecasting subscriptions: re-level, don't retrain blind

Used as is, the score **under-forecast the targeted period's subscriptions by 55%.** It learned a world where 7% say yes.

Keeping its ranking and shifting only the base rate, using the first three months of the new period, **cut the error to 11%** over the following 13 months (monthly error 12% on average).

In practice: when strategy changes, re-level the forecast on a few weeks of fresh results before trusting it.

![Forecast check](../images/analysis/a8_forecast_check.png)

## What I'd do with this

1. **Roll out the ad, and manage frequency.** Aim for 21–200 impressions per user rather than more reach. Re-test with a larger control (10%+) before acting on day-of-week differences.
2. **Keep the targeted calling strategy.** Cap broad, untargeted lists at 3 calls (71 calls per extra sale beyond that). Keep going on well-targeted lists (about 5).
3. **Call past "yes" customers, over-65s and mobile numbers first.** Use the lead score for ranking, re-levelled monthly for forecasting.
4. **Never let call length into a targeting model.**

## Caveats

- **The A/B test has no timestamps, so novelty effects can't be checked.**
- **Exposure bands are observational**, as explained above.
- **The bank data has no customer ID or costs.** "Calls saved" is counted in calls, not euros.
- **The bank's targeting rules aren't in the data.** The jump to 44% partly reflects information we can't see.

## Data quality notes

Eleven logged rules, in `data/processed/data_quality_log.csv`. The ones that matter:

- **The bank file has no year.** I rebuilt it from row order (May 2008 – Nov 2010, 26 monthly blocks, matching the source).
- **`pdays = 999` means "never contacted".** Turned into a flag, so 999 isn't read as a number.
- **`duration` leaks the outcome.** Excluded from every model.
- **12 exact duplicate calls** dropped.
- **The A/B group sizes are deliberately unequal**, and the small exposure imbalance is corrected by re-weighting.
