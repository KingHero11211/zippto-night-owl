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
