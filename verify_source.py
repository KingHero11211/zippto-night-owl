"""Independent v1.1 audit. Run after build.py and report.py. Standard library only."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from itertools import product
from math import isclose, sqrt, erfc
from statistics import mean, variance
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlencode
from http.server import ThreadingHTTPServer
from threading import Thread
import csv, io, json, re, sqlite3, zipfile
import dashboard

root = Path(__file__).resolve().parent
archive, = root.parent.glob('*.zip')
z = zipfile.ZipFile(archive)
def records(name):
    return csv.DictReader(io.TextIOWrapper(z.open(name+'.csv'), encoding='utf8'))
def index(name, key):
    rows = list(records(name))
    d = {r[key]:r for r in rows}
    assert len(d)==len(rows)
    return d
def money(v):
    return int(Decimal(v)*100)
def check(actual, expected):
    if isinstance(expected,(list,tuple)):
        assert len(actual)==len(expected),(actual,expected)
        for a,b in zip(actual,expected): check(a,b)
    elif isinstance(expected,(float,Decimal)):
        assert isclose(actual,expected,rel_tol=1e-10,abs_tol=1e-5),(actual,expected)
    else: assert actual==expected,(actual,expected)

stores=index('stores','store_id')
customers=index('customers','customer_id')
riders=index('riders','rider_id')
assign=index('experiment_assignment','customer_id')
assert customers.keys()==assign.keys()
assert {a['assigned_at'] for a in assign.values()}=={'2026-09-28'}
arm={u:a['experiment_group'] for u,a in assign.items()}
size=Counter(arm.values())
rates={int(r['hour']):money(r['rider_cost_per_order']) for r in records('cost_rider_by_hour')}
cost=json.loads(z.read('cost_sheet.json'),parse_float=Decimal)
pack=money(cost['packaging_cost_per_order'])
fixed=money(cost['night_store_cost_per_store_per_night_inr'])
ist=timezone(timedelta(hours=5,minutes=30))
launch=datetime(2026,9,28,tzinfo=ist)
seen=set()
orders={}
refund={}
audit=Counter()
nights=Counter()
for r in records('orders'):
    oid=r['order_id']
    audit['raw']+=1
    audit['UTC raw']+=r['created_at'].endswith('Z')
    if oid in seen:
        audit['duplicate']+=1
        continue
    seen.add(oid)
    if r['is_test']=='True':
        audit['test after dedup']+=1
        continue
    store=r['store_id']
    city=stores[store]['city']
    if city!=r['city']: audit['normalize '+repr(r['city'])]+=1
    g=money(r['gmv'])
    if r['status']=='REFUNDED':
        assert g<0 and oid.endswith('-R')
        refund[oid[:-2]]=-g
        audit['refund ledger']+=1
        continue
    if r['status']=='CANCELLED':
        audit['cancelled']+=1
        continue
    assert r['status']=='DELIVERED'
    audit['delivered']+=1
    dt=datetime.fromisoformat(r['created_at'])
    t=dt.astimezone(ist) if dt.tzinfo else dt.replace(tzinfo=ist)
    week=1+(t-launch).days//7
    band='night' if t.hour in range(4) else 'day'
    user=r['customer_id']
    rider=r['rider_id']
    assert user in customers and rider in riders
    late=float(r['delivered_minutes'])>int(r['promised_minutes'])
    orders[oid]=(user,store,rider,city,t.replace(tzinfo=None).isoformat(),week,t.hour,band,g,money(r['discount']),money(r['delivery_fee']),int(not late))
    if band=='night':
        assert week>=1 and stores[store]['night_enabled']=='True'
        nights[store,t.date().isoformat()]+=1

db=sqlite3.connect((root/'night.sqlite').as_uri()+'?mode=ro',uri=True)
assert set(refund)<=orders.keys()
assert dict(db.execute('select parent,amount from refunds'))==refund
assert len(orders)==db.execute('select count(*) from orders').fetchone()[0]
for oid,*row in db.execute('select * from orders'): check(row,orders[oid])
calendar={(s,(launch+timedelta(days=i)).date().isoformat()) for s,v in stores.items() if v['night_enabled']=='True' for i in range(56)}
assert set(nights)==calendar  # observed v1.1; test_empty covers counterfactual
assert {(s,d,n,f) for s,d,n,f in db.execute('select store_id,d,n,fixed from nights')}=={(s,d,nights[s,d],fixed) for s,d in calendar}
audit.update({'empty store nights':0,'unmatched refunds excluded':0})
assert dict(audit)==dict(db.execute('select issue,n from audit'))

# Independently reconstruct costs per delivered order, including its parent's refund.
facts={}
for oid,(u,s,r,c,t,w,h,b,g,discount,fee,on) in orders.items():
    if w<1: continue
    revenue=float(cost['gross_margin_on_goods']*(g-discount)+fee)
    allocation=fixed/nights[s,t[:10]] if b=='night' else 0
    cm=revenue-rates[h]-pack-allocation
    facts[oid]=(u,s,c,w,b,arm[u],g,refund.get(oid,0),on,cm)
    if b=='night': assert fee==(2500 if arm[u]=='control' else 0)
    else: assert allocation==0
assert len(facts)==db.execute('select count(*) from fact').fetchone()[0]
for oid,r,cm in db.execute('select id,refund,revenue-ridercost-packaging-fixedcost from fact'):
    check((r,cm),(facts[oid][7],facts[oid][-1]))

def metrics(rows):
    counts=Counter(r[0] for r in rows)
    n=len(rows)
    g=sum(r[6] for r in rows)/100
    return (n,g,g/n,sum(r[9] for r in rows)/100/n,100*sum(n>=2 for n in counts.values())/len(counts),100*sum(r[8] for r in rows)/n)
bands={b:[r for r in facts.values() if r[4]==b] for b in ('day','night')}
m={b:metrics(rs) for b,rs in bands.items()}
sales=Counter()
city_orders=defaultdict(list)
for r in facts.values():
    sales[r[2]]+=(r[6]-r[7])/100
    if r[4]=='night': city_orders[r[2]].append(r)
worst=min((metrics(rs)[3],c) for c,rs in city_orders.items())
freq={a:sum(r[5]==a for r in bands['night'])/size[a] for a in size}
answers=[
 [(len(orders),)],sales.most_common(),[(100*len(bands['night'])/len(facts),)],
 *[[(b,m[b][i]) for b in bands] for i in (2,5,3)],[(worst[1],worst[0])],[(m['night'][4],)],
 [(b,100*sum(r[7] for r in rs)/sum(r[6] for r in rs)) for b,rs in bands.items()],
 [(audit['duplicate'],)],[(audit['UTC raw'],)],[(a,freq[a],100*(freq[a]/freq['control']-1)) for a in sorted(size)]]
report=(root/'report.md').read_text(encoding='utf8')
def report_value(value):
    if isinstance(value,float):
        return f'{value:,.4f}'.rstrip('0').rstrip('.') if round(value,4) else '0'
    return str(value)
for block,expected in zip((root/'answers.sql').read_text().strip().split('-- ')[1:],answers,strict=True):
    title,sql=block.split('\n',1)
    check(db.execute(sql).fetchall(),expected)
    rendered=' / '.join(', '.join(report_value(x) for x in row) for row in expected)
    sql_display=' '.join(sql.split()).replace('<','&lt;')
    assert f'| {title} | {rendered} | <code>{sql_display}</code> |' in report,title
    print(title, 'PASS')

# Recalculate all experiment table entries directly from user totals.
report=(root/'report.md').read_text(encoding='utf8')
for w in range(9):
    data=defaultdict(lambda:[0,0,0])
    for u,s,c,week,b,a,g,ref,on,cm in bands['night']:
        if w and week!=w: continue
        v=data[u]; v[0]+=1; v[1]+=g/100; v[2]+=cm/100
    for metric in (['orders/user'] if w else ['converted','orders/user','AOV','CM/order','CM/user']):
        values={}
        for a in size:
            totals=[data[u] for u in arm if arm[u]==a]
            den=[v[0] if metric in ('AOV','CM/order') else 1 for v in totals]
            num=[{'converted':int(n>0),'orders/user':n,'AOV':g,'CM/order':cm,'CM/user':cm}[metric] for n,g,cm in totals]
            estimate=sum(num)/sum(den)
            se2=variance(x-estimate*y for x,y in zip(num,den))/(size[a]*mean(den)**2)
            values[a]=(estimate,se2)
        c,v=values['control']; f,v2=values['free_delivery']; d=f-c; se=sqrt(v+v2)
        expected=[c,f,d,d-1.96*se,d+1.96*se,erfc(abs(d/se)/sqrt(2))]
        prefix=f"{w or 'all'} | {metric} | "
        cells=next(line.strip().strip("|").strip()[len(prefix):] for line in report.splitlines() if line.strip().strip("|").strip().startswith(prefix)).split(' | ')
        for cell,x in zip(cells,expected,strict=True):
            if cell.startswith('<'): assert x<float(cell[1:])
            else: assert abs(float(cell)-x)<=0.00005001,(w,metric,cell,x)
print('All 13 experiment rows match to displayed precision.')

# Exercise the HTTP routes on an ephemeral local port. Compare displayed KPIs
# and every store row in each selected view to the raw rows used above.
class Quiet(dashboard.Handler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
Thread(target=server.serve_forever,daemon=True).start()
origin='http://127.0.0.1:'+str(server.server_port)
client=build_opener(ProxyHandler({}))
cases=[{}, {'band':'night'}, {'band':'day'}]
cases += [dict(zip(('city','band','week','grp'),v)) for v in product(sorted(sales),bands,map(str,range(1,9)),sorted(size))]
from aggregate_data import Aggregates, METRICS
aggregate=Aggregates(root/'public_metrics.json')
for p in cases:
    html=client.open(origin+'/?'+urlencode(p)).read().decode()
    selection=[r for r in facts.values() if all(str(r[i])==p[k] for k,i in [('city',2),('band',4),('week',3),('grp',5)] if k in p)]
    expected_metrics=metrics(selection)
    check(tuple(aggregate.metric(p,label) for label in METRICS[:6]),expected_metrics)
    def compare(cells,vals):
        # Binary sums can land on different sides of an exact half-paise.
        for cell,x in zip(cells,vals,strict=True):
            assert abs(float(cell.replace(',',''))-x)<=0.0050001,(p,cell,x)
    compare(re.findall(r'<article class="kpi">[^<]+<b class="value">([^<]+)</b>',html),metrics(selection))
    bystore=defaultdict(list)
    byweek=defaultdict(list)
    for r in selection:
        bystore[r[1]].append(r)
        byweek[r[3]].append(r)
    detail=re.findall(r'<tr><th scope="row">([^<]+)</th>(.*?)</tr>',html)
    assert len(detail)==len(bystore)+len(byweek)
    for key,content in detail:
        cells=re.findall(r'<td data-label="[^"]+">([^<]+)</td>',content)
        if key.isdigit():
            v=metrics(byweek.pop(int(key)))
            compare(cells[:-1],(v[0],v[3]))
        else:
            subset=bystore.pop(key)
            v=metrics(subset)
            store_scope=dict(p,city=subset[0][2],store=key)
            check(tuple(aggregate.metric(store_scope,label) for label in METRICS[:6]),v)
            compare(cells[:-1],v)
        assert cells[-1]==('Loss' if v[3]<0 else 'Gain' if v[3]>0 else 'Break-even')
    assert not bystore and not byweek
    charts=json.loads(re.search(r'id="chart-data">(.*?)</script>',html)[1])
    for w in charts['weeks']:
        v=metrics([r for r in selection if r[3]==int(w['label'][1:])])
        check((w['orders'],w['cm']),(v[0],v[3]))
for route in ('report','memo','guide'):
    assert client.open(origin+'/'+route).status==200
server.shutdown();server.server_close()
print(len(cases),'HTTP views and all their store rows match. Report, memo and guide respond.')

# Bonus targets, recomputed from the independently constructed raw-file facts.
import bonus
forecast_cases=0
for city in ['',*sorted(sales)]:
    for group in ['',*sorted(size)]:
        subset=[r for r in bands['night'] if (not city or r[2]==city) and (not group or r[5]==group)]
        observed=Counter(r[3] for r in subset)
        series=[observed[w] for w in range(1,9)]
        counts,weekly,mae,error=bonus.forecast(db,city,group)
        check(counts,series)
        check(4*weekly,sum(series[-4:]))
        check(mae,mean(abs(series[i]-mean(series[i-4:i])) for i in range(4,8)))
        check(error,sum(series[4:])-sum(series[:4]))
        forecast_cases+=1
initial=bonus.ask(db,'on-time rate at night in Bengaluru for control in week 8')
follow=bonus.ask(db,'What about Mumbai?',initial['context'])
for city,response in [('Bengaluru',initial),('Mumbai',follow)]:
    subset=[r for r in bands['night'] if r[2]==city and r[3]==8 and r[5]=='control']
    check(response['rows'][0][0],metrics(subset)[5])
print(f'{forecast_cases} forecast histories, estimates and backtests match the source ZIP. Filtered on-time chat and follow-up match.')

night_users={r[0] for r in bands['night']}
day_orders=Counter(r[0] for r in bands['day'])
expected=[]
for flag in (False,True):
    counts=[day_orders[u] for u in assign if (u in night_users)==flag]
    expected.append((int(flag),len(counts),sum(counts),mean(counts),sum(n*n for n in counts)))
check(db.execute((root/'day_ordering.sql').read_text()).fetchall(),expected)
print('Day-order cohorts and both second moments match raw data. Aggregate dashboard matches 131 source views and stores.')
