# Findings: LifeSnaps health band study (2021–2022)

Every number here comes from `analysis_stats.json`, which `step6_analysis.py` writes. Charts are in `images/analysis/`.

**The data:** 71 adults in Europe wore a Fitbit Sense smartwatch in the RAIS research study, in two rounds:

- **Round 1:** 41 people, starting May–June 2021
- **Round 2:** 29 people, starting October–November 2021
- **One participant** never wore the band for a full day.

The public release has 7,410 participant-days. Each day carries activity, sleep, heart rate and Fitbit's stress score, plus mood check-ins (answered on 31% of days) and surveys (personality, anxiety, mood, exercise motivation).

The dataset is small in people (71) and large in days. So every health finding below compares each person **with themselves**, and every number comes with how many people it rests on.

---

## 1. A third of the "data" is the band sitting in a drawer

![Wear](../images/analysis/a1_wear_reality.png)

- **No wear at all:** 35% of participant-days have no heart-rate signal. Fitbit still writes a row for them, with a median 1,613 kcal (its estimate of resting metabolism) and 1,440 "sedentary" minutes. Step data exists on only 2% of them.
- **Why that matters:** an analysis that takes the rows at face value finds a population that burns calories while sitting perfectly still for 24 hours.
- **What I used instead:** heart-rate minutes show when the band was really worn, and only days with 10+ hours of signal count as valid. That's 57% of rows.
- **The rule is a choice, so it's a slider:** the dashboard lets you move it. At 6 hours there are 4,452 valid days; at 14 hours, 3,801.

## 2. Wear fades steadily, in both rounds alike

![Engagement](../images/analysis/a2_engagement_curve.png)

- **The decline:** in week 1, 91% of participants have a valid day on any given day. By week 8, it's 64%.
- **Comparing rounds:** each person's clock starts on their own first valid day. Eight people started wearing the band weeks or months after signing up. On that basis, Round 1 (summer) and Round 2 (winter) decay almost identically: adherence 78% vs 75%, dropout 22% vs 21%.
- **Engagement tiers over the 8 weeks:**
  - 44 participants wore it on 80%+ of days.
  - 12 wore it on 50–80% of days.
  - 14 wore it on under half.
  - 15 of 70 (21%) stopped completely: no valid day in the last two weeks. The median dropout's last valid day was day 29.

**What it means:** the decline isn't seasonal and isn't a quirk of one round. It's what an 8-week wearable study looks like, which makes it forecastable.

## 3. Forecast: plan for 77% of the data, not 91%

![Forecast](../images/analysis/a3_engagement_forecast.png)

I fitted four engagement curves on Round 1 and tested them on Round 2, five months later (an out-of-cohort test).

| Model | Daily error (points) | Valid days per person, predicted vs actual |
|---|---|---|
| **Linear decay** | **3.7** | 43.6 vs 42.2 (+3%) |
| Logistic on log(day) + weekend | 4.0 | +4% |
| Round 1's own curve | 4.6 | +3% |
| Flat week-1 rate | 16.7 | **+21%** |

- **The usual mistake:** "people wear it like they do in week 1" overstates the data by about a fifth.
- **Planning figure:** refitted on both rounds, a new 100-person, 8-week study should budget for about **4,306 valid participant-days (80% range 4,061–4,537) out of 5,600**. Expect about 63% still wearing in week 8 (range 56–70%).
- **Practical use:** recruit about 30% more people than the analysis needs, or plan engagement support for weeks 3–5, where the curve bends.

## 4. Resting heart rate is personal, and Fitbit's is already smoothed

![Baselines](../images/analysis/a4_personal_baseline.png)

- **Spread across people:** typical resting heart rates run from 47 to 79 bpm.
- **Spread within a person:** about ±2.6 bpm (SD). **87% of all variation is between people**, so a "high" resting heart rate only means something against that person's own baseline.

Next-day resting HR, forecast from earlier days only (3,573 days, 68 people):

| Method | Mean error | Within 3 bpm |
|---|---|---|
| Yesterday's value | 1.0 bpm | 99% |
| Exponentially weighted average | 1.4 bpm | 91% |
| Personal 28-day baseline | 2.1 bpm | 76% |
| Population average | 5.9 bpm | 33% |

Yesterday's value wins because Fitbit's resting heart rate is already a multi-day smoothed estimate: day-to-day changes have an SD of only 1.3 bpm. So **a jump of 3+ bpm over your own 28-day baseline is unusual and worth flagging**, and that's the label used here.

## 5. People feel a short night; the watch only faintly does

![Short sleep](../images/analysis/a5_short_sleep_effects.png)

I compared each person's nights under 6 hours (29% of tracked nights) with their own other nights. The 95% intervals come from resampling participants.

| After a short night | Effect | 95% CI | People |
|---|---|---|---|
| Report feeling tired | **+8.5 points** | +1.8 to +16.5 | 36 |
| Report feeling rested | −6.5 points | −13.6 to +0.6 | 36 |
| Fitbit stress score (higher = calmer) | −2.8 | −3.5 to −2.0 | 28 |
| Resting heart rate | +0.5 bpm | +0.3 to +0.8 | 52 |
| Steps | +7.7% | +2.4% to +13.0% | 52 |

- **What people say:** they say they're tired, clearly.
- **What the watch says:** it agrees only faintly. Half a beat per minute is real but tiny. The stress-score drop is partly built in, because Fitbit's stress score includes a sleep component.
- **The odd one:** steps go *up* after short nights. That points to busy, late days rather than tiredness making people move more.

## 6. A raised resting heart rate on its own isn't felt

![Day status](../images/analysis/a6_day_status.png)

Each valid day gets a status:

- **Raised resting heart rate:** 1.5+ personal SDs and 3+ bpm above the person's own baseline.
- **Short night:** under 6 hours asleep.
- **Both,** or **Normal.**

How the statuses check out against what people reported:

| Day status | Felt tired | Fitbit stress score |
|---|---|---|
| Normal | 37% | 76.5 |
| Short night | 44% | 76.1 |
| Raised resting HR alone | 33% | 75.6 |
| **Raised HR + short night** | **49%** | **72.7** |

- **Raised HR alone:** within the same person, it shifts "tired" by +0.8 points (95% CI −10 to +11), so no detectable effect.
- **Raised HR with a short night:** this combination is the one that lines up with how people feel. In the dashboard, a raised resting HR on its own is a **"watch"** signal, not an alert.

## 7. The band comes off at night, which is why sleep data is thinner

![Hourly](../images/analysis/a7_hourly_patterns.png)

- **Night vs day:** even on valid days, the band is worn 85% of the time between midnight and 6 am, against 95% between 9 am and 9 pm. The low point is 4 am at 84%.
- **The likely reason:** people charge it overnight. That's why sleep is tracked on only 79% of valid days.
- **Weekends:** 12% more steps, with the busiest hour moving from 19:00 (the after-work walk) to 13:00.
- **Activity overall:** on valid days, 34% reach 10,000 steps and 24% stay under 5,000.

## 8. Who fades, and the early warning sign

![Fading](../images/analysis/a8_fading_drivers.png)

- **The question:** on a day someone **did** wear the band, will they wear it on 3 or fewer of the next 7 days? That's 173 cases across 70 people. Going fully dark for a week was too rare to model (31 cases).
- **How it was tested:** participants were held out (GroupKFold), so no one is scored by a model that saw them.

| Model | AUC (95% CI) | Top 10% of scores hold |
|---|---|---|
| **Logistic regression** | **0.77 (0.68–0.85)** | **39% of fades** |
| "Valid days last week" alone | 0.76 (0.68–0.83) | 25% |
| Gradient boosting | 0.72 | 35% |

- **Ranking:** the model barely beats the simple rule on AUC.
- **Concentration:** it does concentrate the fades much better at the top. The High tier fades 25% of the time, against 3% for Low.
- **The two strongest warning signs:** fewer hours on the wrist over the last week, and **skipped mood check-ins**. People stop answering the app before they stop wearing the watch.
- **What it means:** a falling check-in rate is a cheap, early prompt for a coordinator to get in touch.

## 9. Who sticks with it

- **Survey responders:** participants who answered any survey wore the band on 80% of days, against 63% for those who never did. Engagement is one habit, not two.
- **Age:** those 30 and over did better than under-30s (82% vs 71% of days, 31 vs 37 people).
- **Personality:** no reliable signal. The strongest of five traits was intellect (ρ 0.29, p 0.04, n 49), which doesn't survive testing five traits at once.

## Caveats

- **Sample:** 71 volunteers in Europe who agreed to wear a smartwatch for research. They aren't a population sample, so these are patterns, not prevalence figures.
- **Fitbit's own measures:** stress score, resting HR and sleep stages are proprietary estimates and can change with firmware updates.
- **Mood check-ins:** they're sparse (answered on 31% of days), so effects on mood rest on 36 people.
- **Privacy:** the publishers anonymised the data (hashed IDs, binned age and BMI). This project goes further and replaces the hashes with P01–P71 before anything reaches Power BI.
