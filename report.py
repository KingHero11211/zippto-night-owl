from build import db,run,one,Path
from math import sqrt,erfc
from statistics import mean,variance
def fmt(x):
    if not isinstance(x,float):
        return str(x)
    if round(x,4)==0:
        return '0'
    return f'{x:,.4f}'.rstrip('0').rstrip('.')
def table(cols,rows):
    def row(cells):
        return '| '+' | '.join(map(fmt,cells))+' |'
    return '\n'.join([row(cols),row(['---']*len(cols)),*(row(r) for r in rows)])+'\n'
def result(sql):
    q=run(sql)
    return table([c[0] for c in q.description],q)
parts=['# Night Owl analysis','## Answer table']
answer_rows=[]
for block in Path('answers.sql').read_text().strip().split('-- ')[1:]:
    title,sql=block.split('\n',1)
    q=run(sql)
    values=' / '.join(', '.join(fmt(x) for x in row) for row in q)
    answer_rows.append((title,values,'<code>'+ ' '.join(sql.split()).replace('<','&lt;')+'</code>'))
    parts+=['### '+title,'```sql\n'+sql.strip()+'\n```',result(sql)]
parts.insert(2,table(['Question','Result','SQLite query'],answer_rows))
parts+=['## Cleaning counts',result('select * from audit'),'## Launch economics by city and band (INR)',result("""select city, band,count(id) orders,sum(gmv)/100. gross,sum(refund)/100. refunded,sum(discount)/100. discounts,sum(fee)/100. fees,sum(revenue)/100. net_revenue,sum(ridercost)/100. rider,sum(packaging)/100. packaging,sum(fixedcost)/100. store,sum(revenue-ridercost-packaging-fixedcost)/100. contribution from fact group by city,band""")]
users=dict(run('select customer_id,experiment_group from experiment_assignment'))
arms=['control','free_delivery']
parts+=['## Assignment and pre-launch balance',result("""with pre as (select user,count(*) n from orders where week<=0 group by user)
select experiment_group,city,count(*) assigned,avg(coalesce(n,0)) pre_orders_per_assigned from experiment_assignment join customers using(customer_id) left join pre on user=customer_id group by experiment_group,city""")]
a=sum(g==arms[0] for g in users.values())
parts+=['50/50 allocation check, two-sided normal approximation p = '+fmt(erfc(abs(2*a-len(users))/sqrt(2*len(users))))+'.']
out=[]
for w in [0,*range(1,9)]:
    data=dict((u,(n,g,m)) for u,n,g,m in run("""select user,count(id),sum(gmv)/100.,sum(revenue-ridercost-packaging-fixedcost)/100. from fact where band='night' and id is not null and (?=0 or week=?) group by user""",w,w))
    for metric in (['orders/user'] if w else ['converted','orders/user','AOV','CM/order','CM/user']):
        stats=[]
        for arm in arms:
            pairs=[]
            empty=run("select coalesce(sum(fixedcost),0)/100. from fact where id is null and grp=? and (?=0 or week=?)",arm,w,w).fetchone()[0]
            members=[u for u,g in users.items() if g==arm]
            for u in members:
                n,g,m=data.get(u,(0,0,0))
                m-=empty/len(members)
                pairs.append({'converted':(int(n>0),1),'orders/user':(n,1),'AOV':(g,n),'CM/order':(m,n),'CM/user':(m,1)}[metric])
            den=mean(y for x,y in pairs)
            rate=mean(x for x,y in pairs)/den
            v=variance(x-rate*y for x,y in pairs)/(len(pairs)*den**2)
            stats.append((rate,v))
        (c,v),(f,v2)=stats
        d=f-c
        se=sqrt(v+v2)
        out.append((w or 'all',metric,c,f,d,d-1.96*se,d+1.96*se,('<0.0001' if erfc(abs(d/se)/sqrt(2))<0.0001 else erfc(abs(d/se)/sqrt(2)))))
parts+=['## Night experiment','Intention to treat. Differences are free minus control. Conversion is a fraction. AOV and CM are INR. Approximate pointwise 95% intervals use independent assigned users and user-level ratio residuals. Shared store costs are treated as observed allocations. Weekly comparisons reuse users and are exploratory.',table(['launch week','metric','control','free','difference','low','high','two-sided p'],out)]

day_sql=Path('day_ordering.sql').read_text()
cohorts=run(day_sql).fetchall()
def cohort_mean_variance(row):
    _,n,total,avg,squares=row
    return (squares-total**2/n)/(n-1)/n
difference=cohorts[1][3]-cohorts[0][3]
radius=1.96*sqrt(sum(map(cohort_mean_variance,cohorts)))
parts+=['## Do night users order more during the day too?',
        'Across the eight launch weeks, a night buyer placed at least one delivered night order. The comparison group comprises all other assigned customers, including those with zero daytime orders. Count each delivered day order once per buyer.',
        table(['Night buyer (1=yes)','Assigned users','Day orders','Day orders per user'],[r[:4] for r in cohorts]),
        f'The observed difference was {difference:+.4f} day orders per assigned customer (approximate independent-user 95% interval {difference-radius:+.4f} to {difference+radius:+.4f}). There is little evidence of higher daytime frequency among night buyers. Same-period self-selection precludes a causal interpretation. The interval describes sampling variability under an independent-customer model.',
        '```sql\n'+day_sql.strip()+'\n```']
parts+=['## Refund sensitivity',result("""select band,sum(revenue-0.22*refund-ridercost-packaging-fixedcost)/100./count(id) cm_per_order_if_goods_margin_reversed from fact group by band""")]
parts += ['## Accounting and population', 'All twelve queries use IST. The launch window starts 28 September at midnight. Night includes 00:00 and ends just before 04:00. Delivered orders determine order counts. Buyer repeat uses distinct buyers in the selected period. Assignment metrics include zero-order users.',
          'The archive counts 340,249 raw records. Removing 3,702 redundant event IDs leaves 336,547. Excluding 900 test events leaves 335,647. Excluding 8,661 cancellations leaves 326,986 financial and delivery events. Separating 10,005 linked refund events leaves 316,981 deliveries. Normalizing timestamps and city spellings preserves row counts.',
          'Net GMV deducts linked refunds from the original basket. For contribution the cost sheet specifies 22% of delivered GMV less discounts inside the parentheses, plus collected fees. Subtract hourly rider cost, packaging and INR 2,300 per enabled store per launch night. Allocate the store-night charge across its delivered orders. A night without orders keeps its cost. The sensitivity above also reverses goods margin on refunds.',
          '## Launch reconciliation (INR)',result('''select band,count(id) orders,sum(revenue)/100 revenue,sum(ridercost)/100 rider,sum(packaging)/100 packaging,sum(fixedcost)/100 store,sum(revenue-ridercost-packaging-fixedcost)/100 contribution from fact group by band'''),
          Path('memo.md').read_text(encoding='utf-8-sig').strip()]
from bonus import forecast, date_range
counts,level,mae,error=forecast(db)
parts+=['## Optional four-week night demand forecast',
        table(['Forecast week (IST)','Expected delivered night orders'],[(date_range(w),level) for w in range(9,13)]),
        f'The last four observed weeks contain {counts[-4:]}. Their mean is {level:,.2f} orders per week. Four rolling one-week backtests have mean absolute error {mae:,.3f}. The single four-week holdout error is {error:+,.0f} orders (actual minus forecast). The estimate assumes the same stores, fees and capacity. It cannot estimate unmet demand or the impact of ending the fee waiver.',
        '## Optional ask-the-data chat',
        'Open Ask the data from the local dashboard. Q1 through Q12 execute the report queries. Metric questions can select city, night/day, week and assignment. Each answer shows the SQL and bound values; a follow-up can change a filter. Unsupported questions request clarification.']
parts+=['## AI judgment',Path('README.md').read_text(encoding='utf-8-sig').split('## AI judgment and walkthrough')[1].split('For a 20-minute walkthrough')[0].strip()]
Path('report.md').write_text('\n\n'.join(parts),encoding='utf8')
