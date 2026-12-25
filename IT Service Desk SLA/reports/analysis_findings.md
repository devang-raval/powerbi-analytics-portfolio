# IT service desk SLA: what I found

Every number here comes from `reports/analysis_stats.json`, which `step6_analysis.py` writes. If the pipeline is rerun and a number changes, this file is the thing to update.

**The short version:** this log looks like a desk going live on a new ticketing tool. It took four weeks to settle. Once it did, about three in four tickets met SLA. The breaches that are left aren't about workload. They're about where a ticket lands first and how many times it gets passed on. Critical and High tickets almost never meet their SLA, which says the targets are wrong, not just the work. A score at ticket creation finds half the future breaches in a fifth of the tickets.

---

## 1. The first four weeks are a different desk

| | Stabilisation (1–27 Mar) | Steady state (28 Mar – 31 May) |
|---|---|---|
| Tickets | 7,385 | 17,052 |
| SLA met | 33.6% | 76.3% |
| Median time to resolve | 76.6 hours | 4.4 hours |

The worst week was 7 March: **4% of tickets met SLA** and the median ticket took 99 hours. The open backlog peaked at **2,119 on 21 March**, then settled around 1,370. By late May, the median ticket was resolved in about two hours.

Two fields also changed meaning in March. `knowledge` was ticked on 97% of tickets in the first week and almost none after mid-March. `u_priority_confirmation` went from 48% to 94%. That's a tool or process being bedded in, not a change in the tickets themselves.

**Why it matters:** anything averaged over the whole window, whether an SLA rate, a model or a forecast, blends two different operations. I defined steady state with a simple rule (the first full week at or above 70% SLA, which was 28 March) and used only that period for the model and the forecast.

![Stabilisation](../images/analysis/a1_stabilisation.png)

## 2. The calendar is Brazilian

On a normal working day the desk gets about 368 tickets. At weekends it gets about 42. Some weekdays were as quiet as a weekend, and every one of them falls on a Brazilian national holiday: Good Friday, Tiradentes (21 April), Corpus Christi (26 May), plus the Friday after each Thursday holiday. **On those days volume drops 81%.**

The dataset doesn't say where the company is. The holidays do. The forecast takes this into account. Mondays are also about 15% busier than the rest of the week (median 412 vs about 365).

![Daily volume](../images/analysis/a2_daily_volume.png)

## 3. Priority works backwards

| Priority | Tickets (steady state) | SLA met | Median time to resolve |
|---|---|---|---|
| Critical | 115 | 17% | 38.9 hours |
| High | 211 | 3% | 27.4 hours |
| Moderate | 16,311 | 77% | 4.4 hours |
| Low | 415 | 96% | 0.3 hours |

Critical tickets take **nine times longer** to resolve than Moderate ones and almost never meet SLA. There are two possible explanations, and they need different fixes:

- **The targets are unrealistic.** If a Critical SLA is something like 2 hours for problems that genuinely take a day and a half, the SLA is measuring the wrong thing. That calls for renegotiating the targets.
- **High priority doesn't actually change how tickets are handled.** If they sit in the same queue as everything else, that calls for a separate route for P1/P2.

Both are probably true to some degree. Either way, the current P1/P2 SLA tells the business nothing, because it's always red.

![Priority](../images/analysis/a3_priority.png)

## 4. Handoffs are where SLA is lost

| Reassignments | 0 | 1 | 2 | 3 | 4 | 5+ |
|---|---|---|---|---|---|---|
| SLA met | 88% | 71% | 51% | 45% | 40% | 21% |

**Each handoff costs about 12 points of SLA.** I labelled tickets passed on three or more times as "ping-pong". They're **9% of tickets but 25% of breaches**, they breach 63% of the time (vs 20% for the rest), and their median resolution time is 164 hours.

Routing shows the same pattern. **53% of tickets land on Group 70 first.** Group 70 is clearly the front-line service desk: it resolves 73% of what it receives. Those tickets breach **11%** of the time. Tickets that skip Group 70 and go straight to a resolver group breach **38%** of the time.

Part of that gap is selection: harder problems may get routed straight to specialists. But when a ticket changes groups at all, its breach rate triples (42% vs 14%). That points at routing quality, not only ticket difficulty.

**The dashboard's handoff slider** sizes the prize. If half of the ping-pong tickets were routed right first time and then breached like everything else, that's about **343 fewer breaches** in nine weeks, roughly an 8% cut.

![Handoffs](../images/analysis/a4_handoffs.png)

A few other things:

- **Tickets that wait on the user breach 59% of the time** (vs 16%). If the SLA clock doesn't pause while the desk is waiting on the customer, that's worth a conversation with whoever owns the SLA definition.
- **107 frequent callers** (2% of callers, 20+ tickets each) raise 15% of all tickets. The busiest raised 438 in three months, which is almost certainly a system account or a shared mailbox. Their tickets breach only slightly more often (29% vs 23%). The case for dealing with them is volume, not SLA.
- **How busy the desk is when a ticket arrives barely matters.** The backlog at open adds nothing to the model. That's useful to know: the desk isn't breaching because it's swamped.

## 5. A score at ticket creation

I trained a model that scores each ticket the moment it's logged, using only what's known then: priority, category, symptom, location, the group it's routed to, the time, the caller's history and the desk's backlog. Reassignments and the final group come later, so they're deliberately left out.

It's tested **out of time**: trained on tickets before 9 May and tested on the 5,364 tickets after. That's the fair test for something that would run on tomorrow's tickets.

| Model | AUC | Breach rate in the riskiest 10% |
|---|---|---|
| Priority only (today's triage) | 0.55 | 23% |
| Logistic regression (selected) | 0.80 | 62% |
| Gradient boosting | 0.79 | 64% |

**Priority alone is almost useless for spotting breaches.** It's barely better than a coin toss, which matches section 3. The model finds **47% of breaches in the riskiest 20% of new tickets**, against 25% for priority. I chose logistic regression over gradient boosting: it did as well, and it's easier to explain to a team lead.

What it leans on, in order: **the group the ticket is first routed to** (by a distance), the symptom, then priority. Routing again.

In steady state, using out-of-fold scores:

| Risk tier | Tickets | Breached | Share of all breaches |
|---|---|---|---|
| High (≥ 0.50) | 2,047 | 68% | 34% |
| Medium (0.25–0.50) | 4,053 | 35% | 36% |
| Low | 10,952 | 11% | 30% |

The scores are well calibrated: they predict 4,044 breaches against 4,040 actual.

![Breach gains](../images/analysis/a5_breach_gains.png)

## 6. Next two weeks

I compared four models on the last 21 days:

| Model | Error (WAPE) | Error on holidays and bridge days (MAE) |
|---|---|---|
| **Calendar model + trend** | **10%** | 20 tickets |
| Calendar model, no trend | 17% | 21 |
| Holt-Winters (weekly) | 18% | 232 |
| Same as last week | 28% | 300 |

Holt-Winters is actually the best on ordinary working days. But it has no idea about holidays, so it predicts a normal Thursday on Corpus Christi and misses by more than 200 tickets.

The trend term matters because volume is drifting down about **2.6% a week** as the desk settles. Even with it, the model over-forecast the holdout by 8%, so if anything the numbers below are on the high side.

**Forecast for 1–14 June: about 3,310 tickets** (80% range 3,050–3,570), roughly 315 per working day. At the current breach rate by priority, that's **about 760 likely breaches**. The 80% range held 81% of holdout days, so the uncertainty is about right.

![Forecast](../images/analysis/a6_volume_forecast.png)

## 7. Resolver group scorecard

I compared each resolver group to the **resolver-group average (63%)**. Group 70 is left out of that average: it's the front line and keeps the easy tickets, so including it makes almost every specialist team look bad. That was my first version of this chart, and it was misleading.

A group is only labelled above or below average when its 95% interval clears the line. Of 35 resolver groups with 50+ tickets, **12 are clearly above, 16 clearly below and 7 in line.** The spread is wide, from Group 64 at 99% to Group 66 at 33%.

**Caveat:** this isn't adjusted for how hard each group's tickets are. "Below average" means "look here first", not "underperforming".

![Group scorecard](../images/analysis/a7_group_scorecard.png)

## What I'd do with this

1. **Fix routing before adding people.** Workload doesn't predict breaches; first routing and handoffs do. Start with the groups whose tickets bounce most (the ping-pong rate is in the scorecard).
2. **Reset the P1/P2 SLA**, or give P1/P2 its own route. Right now it's always red, so nobody can tell good from bad.
3. **Run the breach score on new tickets** and send the top 20% to a team lead's queue. That's half the breaches.
4. **Check whether the SLA clock pauses** while waiting on the user.
5. **Plan staffing with the holiday calendar.** Holidays and bridge days are a fifth of a normal day.

## Caveats

- **The data is anonymised** (`Group 70`, `Caller 2403`), so I can't name teams or services. Group 70 being the service desk is inferred from its behaviour.
- **The SLA targets themselves aren't in the data**, only whether each ticket met them. Section 3 is about the outcome, not the definition.
- **The model shows association, not cause.** Routing could stand in for ticket difficulty.

## Data quality notes

Ten logged rules, in `data/processed/data_quality_log.csv`. The ones that matter:

- **Missing values are written as `?`**: 894,597 of them. Left as text, `?` becomes the biggest category in several columns.
- **Dates are day-first.** 1/3/2016 is 1 March. With default parsing, 45% of events would have had day and month swapped, without any error.
- **`made_sla` changes during a ticket's life.** It starts true and flips once the ticket breaches. Using it from the wrong event (or using any last-event field as a model input) leaks the answer. The model uses the first event for inputs and the last event only for the outcome.
- **1,556 closed tickets have no resolution time.** I left them blank rather than using the close time, which is about five days later (auto-close).
- **The extract window:** 207 tickets on 29 Feb (a partial day) and 274 opened June 2016 – Feb 2017 (a trickle). Both are flagged and kept out of volume and modelling.
