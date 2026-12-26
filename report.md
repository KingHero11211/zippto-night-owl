# Night Owl analysis

## Answer table

| Question | Result | SQLite query |
| --- | --- | --- |
| 1 Delivered orders, full window | 316981 | <code>select count(*) delivered from orders;</code> |
| 2 Net GMV in INR, ranked | Bengaluru, 32,123,771.74 / Mumbai, 29,164,027.49 / Gurugram, 17,017,372.66 / Hyderabad, 16,815,852.52 | <code>select city,sum(gmv-refund)/100.0 net_gmv from fact group by city order by net_gmv desc;</code> |
| 3 Night share (%) | 16.8904 | <code>select 100.0*count(case when band='night' then id end)/count(id) night_pct from fact;</code> |
| 4 Gross AOV (INR) | day, 575.3008 / night, 475.076 | <code>select band,sum(gmv)/100.0/count(id) aov from fact group by band;</code> |
| 5 On time (%) | day, 66.584 / night, 80.3122 | <code>select band,100*avg(ontime) ontime_pct from fact group by band;</code> |
| 6 Contribution per order (INR) | day, 97.1743 / night, -21.5218 | <code>select band,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact group by band;</code> |
| 7 Lowest city night contribution per order (INR) | Hyderabad, -52.1431 | <code>select city,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact where band='night' group by city order by cm_order limit 1;</code> |
| 8 Repeat among night buyers (%) | 85.7159 | <code>select 100.0*avg(n>=2) repeat_pct from (select user,count(*) n from fact where band='night' and id is not null group by user);</code> |
| 9 Refunded share of gross merchandise value (%) | day, 1.8104 / night, 2.7188 | <code>select band,100.0*sum(refund)/sum(gmv) refund_pct from fact group by band;</code> |
| 10 Redundant rows removed | 3702 | <code>select n from audit where issue='duplicate';</code> |
| 11 UTC rows before any exclusions | 102224 | <code>select n from audit where issue='UTC raw';</code> |
| 12 Night orders per assigned user and relative lift (%) | control, 0.6501, 0 / free_delivery, 0.7467, 14.855 | <code>with rates as (select grp,1.0*count(id)/(select count(*) from experiment_assignment where experiment_group=grp) rate from fact where band='night' group by grp) select grp,rate,100*(rate/(select rate from rates where grp='control')-1) lift_pct from rates;</code> |


### 1 Delivered orders, full window

```sql
select count(*) delivered from orders;
```

| delivered |
| --- |
| 316981 |


### 2 Net GMV in INR, ranked

```sql
select city,sum(gmv-refund)/100.0 net_gmv from fact group by city order by net_gmv desc;
```

| city | net_gmv |
| --- | --- |
| Bengaluru | 32,123,771.74 |
| Mumbai | 29,164,027.49 |
| Gurugram | 17,017,372.66 |
| Hyderabad | 16,815,852.52 |


### 3 Night share (%)

```sql
select 100.0*count(case when band='night' then id end)/count(id) night_pct from fact;
```

| night_pct |
| --- |
| 16.8904 |


### 4 Gross AOV (INR)

```sql
select band,sum(gmv)/100.0/count(id) aov from fact group by band;
```

| band | aov |
| --- | --- |
| day | 575.3008 |
| night | 475.076 |


### 5 On time (%)

```sql
select band,100*avg(ontime) ontime_pct from fact group by band;
```

| band | ontime_pct |
| --- | --- |
| day | 66.584 |
| night | 80.3122 |


### 6 Contribution per order (INR)

```sql
select band,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact group by band;
```

| band | cm_order |
| --- | --- |
| day | 97.1743 |
| night | -21.5218 |


### 7 Lowest city night contribution per order (INR)

```sql
select city,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact where band='night' group by city order by cm_order limit 1;
```

| city | cm_order |
| --- | --- |
| Hyderabad | -52.1431 |


### 8 Repeat among night buyers (%)

```sql
select 100.0*avg(n>=2) repeat_pct from (select user,count(*) n from fact where band='night' and id is not null group by user);
```

| repeat_pct |
| --- |
| 85.7159 |


### 9 Refunded share of gross merchandise value (%)

```sql
select band,100.0*sum(refund)/sum(gmv) refund_pct from fact group by band;
```

| band | refund_pct |
| --- | --- |
| day | 1.8104 |
| night | 2.7188 |


### 10 Redundant rows removed

```sql
select n from audit where issue='duplicate';
```

| n |
| --- |
| 3702 |


### 11 UTC rows before any exclusions

```sql
select n from audit where issue='UTC raw';
```

| n |
| --- |
| 102224 |


### 12 Night orders per assigned user and relative lift (%)

```sql
with rates as (select grp,1.0*count(id)/(select count(*) from experiment_assignment where experiment_group=grp) rate from fact where band='night' group by grp)
select grp,rate,100*(rate/(select rate from rates where grp='control')-1) lift_pct from rates;
```

| grp | rate | lift_pct |
| --- | --- | --- |
| control | 0.6501 | 0 |
| free_delivery | 0.7467 | 14.855 |


## Cleaning counts

| issue | n |
| --- | --- |
| raw | 340249 |
| UTC raw | 102224 |
| delivered | 316981 |
| normalize 'mumbai' | 15371 |
| normalize 'bengaluru ' | 11469 |
| refund ledger | 10005 |
| normalize 'Bangalore' | 11440 |
| normalize 'Bombay' | 15481 |
| normalize 'Gurgaon' | 9078 |
| normalize 'Hyd' | 8904 |
| normalize 'hyderabad ' | 8928 |
| cancelled | 8661 |
| normalize 'gurugram' | 8956 |
| normalize 'BLR' | 11342 |
| test after dedup | 900 |
| duplicate | 3702 |
| unmatched refunds excluded | 0 |
| empty store nights | 0 |


## Launch economics by city and band (INR)

| city | band | orders | gross | refunded | discounts | fees | net_revenue | rider | packaging | store | contribution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bengaluru | day | 48679 | 27,962,302.45 | 511,351.8 | 569,550.8 | 730,185 | 6,756,590.363 | 1,694,742 | 340,753 | 0 | 4,721,095.363 |
| Bengaluru | night | 10070 | 4,806,626.25 | 133,805.16 | 108,174.99 | 118,275 | 1,151,934.2772 | 584,060 | 70,490 | 515,200 | -17,815.7228 |
| Gurugram | day | 25770 | 14,882,048.36 | 266,830.85 | 306,093.25 | 386,550 | 3,593,260.1242 | 897,068 | 180,390 | 0 | 2,515,802.1242 |
| Gurugram | night | 5239 | 2,469,618.56 | 67,463.41 | 57,209.25 | 59,625 | 590,355.0482 | 303,862 | 36,673 | 515,200 | -265,379.9518 |
| Hyderabad | day | 25581 | 14,712,791.02 | 258,966.2 | 301,868.26 | 383,715 | 3,554,118.0072 | 890,202 | 179,067 | 0 | 2,484,849.0072 |
| Hyderabad | night | 5061 | 2,420,228.8 | 58,201.1 | 56,052.32 | 60,150 | 580,268.8256 | 293,538 | 35,427 | 515,200 | -263,896.1744 |
| Mumbai | day | 44353 | 25,506,509.35 | 466,633.9 | 515,594.51 | 665,295 | 6,163,296.2648 | 1,544,258 | 310,471 | 0 | 4,308,567.2648 |
| Mumbai | night | 8973 | 4,243,680.65 | 119,528.61 | 96,642.38 | 101,675 | 1,014,023.4194 | 520,434 | 62,811 | 515,200 | -84,421.5806 |


## Assignment and pre-launch balance

| experiment_group | city | assigned | pre_orders_per_assigned |
| --- | --- | --- | --- |
| control | Bengaluru | 7119 | 3.3581 |
| control | Gurugram | 3798 | 3.4226 |
| control | Hyderabad | 3731 | 3.4457 |
| control | Mumbai | 6254 | 3.4539 |
| free_delivery | Bengaluru | 7255 | 3.3742 |
| free_delivery | Gurugram | 3729 | 3.4229 |
| free_delivery | Hyderabad | 3727 | 3.3662 |
| free_delivery | Mumbai | 6387 | 3.4606 |


50/50 allocation check, two-sided normal approximation p = 0.3389.

## Night experiment

Intention to treat. Differences are free minus control. Conversion is a fraction. AOV and CM are INR. Approximate pointwise 95% intervals use independent assigned users and user-level ratio residuals. Shared store costs are treated as observed allocations. Weekly comparisons reuse users and are exploratory.

| launch week | metric | control | free | difference | low | high | two-sided p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all | converted | 0.2118 | 0.2153 | 0.0035 | -0.0043 | 0.0114 | 0.3773 |
| all | orders/user | 0.6501 | 0.7467 | 0.0966 | 0.067 | 0.1262 | <0.0001 |
| all | AOV | 474.5427 | 475.5359 | 0.9932 | -4.2066 | 6.193 | 0.7081 |
| all | CM/order | -8.3149 | -32.9137 | -24.5987 | -26.1694 | -23.0281 | <0.0001 |
| all | CM/user | -5.4058 | -24.5768 | -19.1711 | -20.5 | -17.8422 | <0.0001 |
| 1 | orders/user | 0.0794 | 0.1084 | 0.029 | 0.0222 | 0.0358 | <0.0001 |
| 2 | orders/user | 0.0789 | 0.1003 | 0.0214 | 0.0149 | 0.028 | <0.0001 |
| 3 | orders/user | 0.0851 | 0.0954 | 0.0103 | 0.0037 | 0.0169 | 0.0023 |
| 4 | orders/user | 0.079 | 0.0904 | 0.0114 | 0.0051 | 0.0177 | 0.0004 |
| 5 | orders/user | 0.0801 | 0.0883 | 0.0082 | 0.0019 | 0.0145 | 0.0112 |
| 6 | orders/user | 0.0815 | 0.0917 | 0.0102 | 0.0038 | 0.0166 | 0.0017 |
| 7 | orders/user | 0.0819 | 0.088 | 0.0061 | -0.0003 | 0.0125 | 0.0619 |
| 8 | orders/user | 0.0843 | 0.0842 | 0 | -0.0063 | 0.0063 | 0.994 |


## Do night users order more during the day too?

Across the eight launch weeks, a night buyer placed at least one delivered night order. The comparison group comprises all other assigned customers, including those with zero daytime orders. Count each delivered day order once per buyer.

| Night buyer (1=yes) | Assigned users | Day orders | Day orders per user |
| --- | --- | --- | --- |
| 0 | 33032 | 113541 | 3.4373 |
| 1 | 8968 | 30842 | 3.4391 |


The observed difference was +0.0018 day orders per assigned customer (approximate independent-user 95% interval -0.0694 to +0.0731). There is little evidence of higher daytime frequency among night buyers. Same-period self-selection precludes a causal interpretation. The interval describes sampling variability under an independent-customer model.

```sql
-- All assigned users, including zero daytime orders, over the same eight weeks.
with per_user as (
 select a.customer_id,
        count(case when f.band='night' then f.id end) nights,
        count(case when f.band='day' then f.id end) days
 from experiment_assignment a left join fact f on f.user=a.customer_id
 group by a.customer_id
)
select nights>0 night_buyer,count(*) users,sum(days) day_orders,
       avg(days) day_orders_per_user,sum(days*days) sum_squared_day_counts
from per_user group by nights>0 order by night_buyer;
```

## Refund sensitivity

| band | cm_per_order_if_goods_margin_reversed |
| --- | --- |
| day | 94.8829 |
| night | -24.3633 |


## Accounting and population

All twelve queries use IST. The launch window starts 28 September at midnight. Night includes 00:00 and ends just before 04:00. Delivered orders determine order counts. Buyer repeat uses distinct buyers in the selected period. Assignment metrics include zero-order users.

The archive counts 340,249 raw records. Removing 3,702 redundant event IDs leaves 336,547. Excluding 900 test events leaves 335,647. Excluding 8,661 cancellations leaves 326,986 financial and delivery events. Separating 10,005 linked refund events leaves 316,981 deliveries. Normalizing timestamps and city spellings preserves row counts.

Net GMV deducts linked refunds from the original basket. For contribution the cost sheet specifies 22% of delivered GMV less discounts inside the parentheses, plus collected fees. Subtract hourly rider cost, packaging and INR 2,300 per enabled store per launch night. Allocate the store-night charge across its delivered orders. A night without orders keeps its cost. The sensitivity above also reverses goods margin on refunds.

## Launch reconciliation (INR)

| band | orders | revenue | rider | packaging | store | contribution |
| --- | --- | --- | --- | --- | --- | --- |
| day | 144383 | 20,067,264.7592 | 5,026,270 | 1010681 | 0 | 14,030,313.7592 |
| night | 29343 | 3,336,581.5704 | 1,701,894 | 205401 | 2,060,800 | -631,513.4296 |


# CFO decision | Night Owl
**End the blanket fee waiver and pause expansion.** Run a time-limited paid-night pilot in Bengaluru, the city nearest break-even. Review individual store commitments before reducing hours elsewhere. Measure incremental total contribution per assigned customer before extending the pilot.

1. **The service loses money at current volume.** Across 29,343 delivered night orders, contribution averaged minus INR 21.52 versus plus INR 97.17 by day. Four enabled stores per city cost INR 515,200 per city over eight weeks. Bengaluru lost INR 17,816 in total. Hyderabad lost INR 52.14 per night order. Closing a store saves its nightly charge only if that cost is avoidable.
2. **Waiving the fee bought frequency at a loss.** Night orders per assigned user rose from 0.6501 to 0.7467 (+14.85%). Contribution per assigned user fell by INR 19.17 (approximate 95% interval for the difference, minus INR 20.50 to minus INR 17.84). Treatment delivered more orders into the same shared store network, so the allocated group margins cannot predict stand-alone pilot economics.
3. **Repeat use has yet to establish a durable treatment effect.** Among night buyers, 85.72% ordered twice or more. The randomized frequency difference fell from +0.0290 orders per assigned user in week one to approximately zero in week eight (95% interval -0.0063 to +0.0063). Eight-week conversion differed by just 0.35 percentage points (95% interval -0.43 to +1.14).

**Decision risks.** Delivery availability itself was never randomized. A fee test cannot identify the effect of closing the service, and eight weeks cannot establish lifetime value. Reversing goods margin on refunded GMV takes night contribution to minus INR 24.36 per order. Confirm refund recovery, avoidable operating costs and any shift from paid daytime purchases before setting the pilot threshold.

## Optional four-week night demand forecast

| Forecast week (IST) | Expected delivered night orders |
| --- | --- |
| 23 Nov – 29 Nov 2026 | 3570 |
| 30 Nov – 06 Dec 2026 | 3570 |
| 07 Dec – 13 Dec 2026 | 3570 |
| 14 Dec – 20 Dec 2026 | 3570 |


The last four observed weeks contain [3538, 3637, 3567, 3538]. Their mean is 3,570.00 orders per week. Four rolling one-week backtests have mean absolute error 89.125. The single four-week holdout error is -783 orders (actual minus forecast). The estimate assumes the same stores, fees and capacity. It cannot estimate unmet demand or the impact of ending the fee waiver.

## Optional ask-the-data chat

Open Ask the data from the local dashboard. Q1 through Q12 execute the report queries. Metric questions can select city, night/day, week and assignment. Each answer shows the SQL and bound values; a follow-up can change a filter. Unsupported questions request clarification.

## AI judgment

AI inspected the archive, authored and ran the cleaning, SQL, calculations, dashboard and checks, and drafted the decision. An initial assertion assumed duplicate IDs had byte-identical records. It failed on the actual data. Comparing differing fields exposed city aliases and alternate timestamp representations. The replacement assertion compares normalized records before dropping duplicates. Check this yourself against a repeated ID. Tests also reconcile parent refunds, join counts, calendar costs and dashboard ratios. These checks establish internal consistency; review the cost-sheet wording independently.

**My independent check.** On the live dashboard, I compared night orders across all four cities with night orders in Bengaluru. Across all cities I saw 29,343 orders and −₹21.52 contribution per order. Bengaluru showed 10,070 orders and −₹1.77 per order.

**My judgment.** I’d test paid night delivery in Bengaluru because its loss of ₹1.77 per order puts it close to break-even. Whether charging a fee brings it to break-even is what I’d test.

**AI’s role.** AI separately checked the contribution calculation against the supplied order and cost data and tested the dashboard filters. I used the live dashboard to make the comparison above.