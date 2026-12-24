-- All monetary columns are paise. Every enabled store incurs cost on each launch night.
create index store_time on orders(store,ts);
create index refund_parent on refunds(parent);
create table nights as
with recursive dates(d) as (
 values('2026-09-28') union all select date(d,'+1 day') from dates where d<'2026-11-22'
)
select store_id,stores.city,d,count(id) n,$fixed fixed
from stores cross join dates left join orders on store=store_id and ts>=d and ts<d||'T04' and band='night'
where night_enabled='True' group by store_id,d;
create unique index night_key on nights(store_id,d);
-- Cost sheet specifies goods margin on gross delivered GMV minus discounts.
-- Refunds are reported separately. No additional fee or operating cost on refund rows.
create table fact as
select o.*,experiment_group grp,coalesce(amount,0) refund,
 $margin*(gmv-discount)+fee revenue,100*rider_cost_per_order ridercost,$pack packaging,
 coalesce(1.0*fixed/n,0) fixedcost
from orders o join experiment_assignment on customer_id=user
join cost_rider_by_hour c on cast(c.hour as integer)=o.hour
left join refunds on refunds.parent=o.id
left join nights on store_id=store and d=date(ts) and band='night'
where week>=1;
-- Empty nights have no group exposure: split shared capacity by city assignment shares.
insert into fact
select null,null,store_id,null,nights.city,d,1+cast((julianday(d)-julianday('2026-09-28'))/7 as int),
 null,'night',0,0,0,null,grp,0,0,0,0,fixed*share
from nights join (
 select city,experiment_group grp,1.0*count(*)/sum(count(*)) over(partition by city) share
 from customers join experiment_assignment using(customer_id) group by city,grp
) a on a.city=nights.city where n=0;
