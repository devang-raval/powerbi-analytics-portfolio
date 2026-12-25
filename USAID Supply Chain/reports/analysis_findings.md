# Findings: USAID supply chain shipments (2006–2015)

Every number here comes from `analysis_stats.json`, which `step6_analysis.py` writes. Charts are in `images/analysis/`.

**The data:** 10,324 line items in 7,030 shipments of HIV medicines (ARVs, 87% of value) and HIV test kits, sent to 43 countries between 2006 and 2015. The total is $1.63 billion of commodities and $68.8M of freight recorded in the file. About half the shipments (49%) came out of regional distribution centres (RDCs, "warehouse" below); the rest went straight from the vendor ("direct drop").

---

## 1. The warehouse route is where lateness lives, and it comes in waves

![Late by year](../images/analysis/a1_late_by_year_route.png)

- Overall, 11.6% of shipments arrived after the scheduled date and 7.4% more than a week after.
- **By route:** warehouse shipments ran 16.5% late, direct ones 7.0%.
- **Over time:** the warehouse late rate wasn't a steady problem. It was 2% in 2007–09, then spiked to 38% in 2011, fell to 8% in 2012, and stayed around 28–36% from 2013 on.
- Month to month the warehouse rate carries over strongly (autocorrelation 0.67). A bad month is usually followed by another bad month.

**What it means:** lateness behaves like an operational state (stock-outs, capacity, a backlog at the RDC) rather than something about individual shipments. The most useful early-warning signal is the warehouse's own recent late rate, not a per-shipment score. Section 6 shows the same thing from the model's side.

## 2. Direct-drop schedules are too neat to trust

![Delay distribution](../images/analysis/a2_delay_distribution.png)

- **87% of direct-drop shipments arrive on the exact scheduled day.** From the warehouses it's 39%, and 43% arrive early.
- International air freight doesn't land on the promised day nine times out of ten. The likelier story is that the scheduled date for direct drops was set, or revised, to the delivery date.
- **So the direct-drop on-time rate is an upper bound.** I didn't "fix" it, because there's nothing to fix it to. I report every late rate by route, and the dashboard shows `On Exact Day %` next to `Late %`.
- The same caution applies to the vendor league table (section 5): the vendors with near-zero late rates are also the ones that land on the exact day 89–100% of the time.

I also flagged 99 shipments delivered 90 or more days *before* schedule (up to 372 days). Those are stale schedules, not fast deliveries, so they're left out of late-rate denominators.

## 3. Freight data: a fifth of the value hides behind "See DN-304 (ID#:10589)"

![Freight recovery](../images/analysis/a5_freight_recovery.png)

The freight and weight columns are text. Besides numbers, they hold four kinds of value:

| What the column says | Lines | What it actually means |
|---|---|---|
| `See DN-304 (ID#:10589)` / `See ASN-…` | 2,445 | freight is on another line of the same shipment (checked: 100% of references point inside the shipment) |
| `Freight Included in Commodity Cost` | 1,442 | the vendor delivered and priced freight in (78% are DDP terms). **Not zero** |
| `Invoiced Separately` | 239 | freight exists but isn't in this file |
| `Weight Captured Separately` | 1,507 | weight isn't in this file |

So freight is a **shipment-level** number stored on one "anchor" line. Lines that say "See …" carry 21% of all commodity value. A per-product or per-country freight analysis that reads only the numeric cells treats that fifth as free. Once the references are resolved, freight is known for 93% of value. The rest is either priced in (5%) or invoiced elsewhere (2%).

I also checked weights against what the packs should weigh. 64 shipments are more than 10x off. The worst, ASN-161, records 857,354 kg for test kits that should weigh about 1,040 kg. They're kept but left out of every cost-per-kg figure.

## 4. Air isn't 6x the price of ocean. It's 1.65x, and consolidation is the bigger lever

![Air premium](../images/analysis/a3_air_premium.png)
![Scale](../images/analysis/a4_freight_scale.png)

- **The raw comparison:** median freight is $10.01 per kg by air and $1.68 by ocean, a 6x gap. That's the number that usually ends up on a slide.
- **Why it misleads:** air shipments are small (median 655 kg against 5,687 kg by sea), and freight per kg falls steeply with size.
- **Like-for-like:** a regression on log freight with weight, mode, year and region (R² 0.61, 5,900 shipments) puts air at **1.65x** ocean for the same weight, year and region. Truck comes out at 0.91x.
- **Economies of scale:** freight rises with weight to the power 0.52. **Doubling a shipment's weight raises its freight by only 43%.**

**What it means for cost-saving ideas:**

- **Moving 20% of air freight to sea** saves about $3.4M on this history. It costs roughly 79 extra days in transit (direct-drop median PO-to-delivery: 95 days by air, 174 by sea). For HIV medicines that's a stock-cover decision, not just a freight one.
- **Merging 20% of shipments in pairs** saves about $3.9M, with no change of mode.
- Using the raw 6x gap would have overstated the mode-shift saving almost fourfold.

Both what-ifs are sliders in the dashboard.

## 5. Vendors and countries, judged fairly

![Vendors](../images/analysis/a8_vendor_scorecard.png)

**Vendors (direct drop, 30+ shipments, Wilson 95% intervals against the 7.0% direct-drop average):**

- **Worse than average:** Aurobindo (17.0%), Orgenics (13.7%) and Cipla (13.6%). Their whole interval sits above the average.
- **Better than average:** seven vendors, but read those with section 2 in mind. Their deliveries also land on the exact scheduled day 89–100% of the time.

![Countries](../images/analysis/a9_country_vs_mix.png)

**Countries:** a raw late rate punishes countries served by trucks from a warehouse, because that route is slow everywhere. So each country's late rate is compared with what its own mix of routes and modes would give at global average performance.

- **Later than their mix predicts:** South Africa (20.3% late vs 11.0% expected) and DR Congo (21.2% vs 10.4%), plus Nigeria, the biggest market by shipments (12.4% vs 10.2%). Burundi is also flagged, though on only 60 shipments.
- **Better than their mix predicts:** Vietnam, Haiti, Rwanda and Namibia.

South Africa and DR Congo are where a country-level conversation is worth having.

## 6. The late-risk model: limited use

![Model](../images/analysis/a7_risk_gains.png)

I scored each shipment with only what's known at booking: route, mode, INCO term, country, vendor, product, size, month and quote lead time. Training used 2007–13 and testing used 2014–15 (out-of-time).

| Test set | Baseline (route × mode rate) | Gradient boosting |
|---|---|---|
| All 2014–15 shipments (AUC) | 0.736 | **0.745** |
| Warehouse shipments only (AUC) | 0.522 | 0.557 |

- The score does sort shipments: the top 20% hold 42% of late shipments, and the High tier runs 38% late against 3% for Low.
- **But almost all of that comes from knowing the route.** Inside the warehouse flow the model is close to a coin toss. Adding workload and each country's recent late rate didn't change that (tested and left out).
- Together with section 1, the conclusion is that warehouse lateness is driven by the period, not by the shipment.

**Recommendation:** use the tier for route-level triage, and monitor the warehouse's rolling late rate (`Late % Rolling 3M` in the dashboard) as the real early warning.

## 7. Forecast: about 884 shipments in the next 12 months

![Forecast](../images/analysis/a6_forecast.png)

- **Method:** four models, rolling-origin backtest (4 origins × 12 months).
- **Shipments:** Holt-Winters wins (WAPE 19%, bias −0.7%). Sep 2015 – Aug 2016 should bring about **884 deliveries (80% range 801–968)**, slightly up on the last 12 months (835) but below the 12 months before that (978).
- **Commodity value:** much lumpier. One large order moves a month by millions, so no model beats a trailing 12-month mean (WAPE 31%). The forecast is $263M, with an 80% range of $245–332M.
- **Freight bill:** applying the last year's 3.77% freight-to-value ratio gives an indicative **$9.9M** (range $9.2–12.5M).

## Caveats

- **Freight coverage:** only freight recorded in this file is counted. DDP shipments (freight in the price) and "invoiced separately" shipments sit outside every freight rate.
- **Direct-drop on-time is an upper bound** (section 2).
- **Value-range precision:** the 80% range for value comes from only seven one-year-ahead errors, so treat its edges as rough.
- **Dataset:** USAID's public SCMS delivery history. Prices and freight are as recorded by the programme at the time.
