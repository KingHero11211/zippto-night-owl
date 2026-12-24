-- 1 Delivered orders, full window
select count(*) delivered from orders;
-- 2 Net GMV in INR, ranked
select city,sum(gmv-refund)/100.0 net_gmv from fact group by city order by net_gmv desc;
-- 3 Night share (%)
select 100.0*count(case when band='night' then id end)/count(id) night_pct from fact;
-- 4 Gross AOV (INR)
select band,sum(gmv)/100.0/count(id) aov from fact group by band;
-- 5 On time (%)
select band,100*avg(ontime) ontime_pct from fact group by band;
-- 6 Contribution per order (INR)
select band,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact group by band;
-- 7 Lowest city night contribution per order (INR)
select city,sum(revenue-ridercost-packaging-fixedcost)/100/count(id) cm_order from fact where band='night' group by city order by cm_order limit 1;
-- 8 Repeat among night buyers (%)
select 100.0*avg(n>=2) repeat_pct from (select user,count(*) n from fact where band='night' and id is not null group by user);
-- 9 Refunded share of gross merchandise value (%)
select band,100.0*sum(refund)/sum(gmv) refund_pct from fact group by band;
-- 10 Redundant rows removed
select n from audit where issue='duplicate';
-- 11 UTC rows before any exclusions
select n from audit where issue='UTC raw';
-- 12 Night orders per assigned user and relative lift (%)
with rates as (select grp,1.0*count(id)/(select count(*) from experiment_assignment where experiment_group=grp) rate from fact where band='night' group by grp)
select grp,rate,100*(rate/(select rate from rates where grp='control')-1) lift_pct from rates;
