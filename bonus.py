"""Local bonus analyses. Query templates use bound parameters throughout."""
from datetime import date,timedelta
from html import escape
from pathlib import Path
from statistics import mean
import re
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parent
LAUNCH=date(2026,9,28)
HISTORY_SQL="""select week, count(id) from fact
where band='night' and (?='' or city=?) and (?='' or grp=?)
group by week order by week"""
def forecast(db,city='',grp=''):
    history=dict(db.execute(HISTORY_SQL,(city,city,grp,grp)))
    if db.execute('select min(week),max(week),count(distinct week) from fact').fetchone()!=(1,8,8):
        raise ValueError('Forecast requires eight complete launch weeks from the v1.1 dataset.')
    counts=[history.get(w,0) for w in range(1,9)]
    return forecast_counts(counts)

def forecast_counts(counts):
    level=mean(counts[-4:])
    errors=[counts[i]-mean(counts[i-4:i]) for i in range(4,8)]
    return counts,level,mean(abs(e) for e in errors),sum(counts[4:])-4*mean(counts[:4])

def pick(name,values,current,label):
    choices=[('', 'All')]+[(v,v.replace('_',' ')) for v in values]
    if current not in dict(choices): raise ValueError('Unknown selection.')
    return '<label>'+label+f'<select name="{name}">'+''.join(
        f'<option value="{escape(v)}"'+(' selected' if v==current else '')+'>'+escape(text)+'</option>'
        for v,text in choices)+'</select></label>'

def date_range(w):
    start=LAUNCH+timedelta(weeks=w-1)
    return f'{start:%d %b} – {start+timedelta(days=6):%d %b %Y}'

def forecast_page(db,params):
    city=params.get('city',''); grp=params.get('grp','')
    fields=''.join(pick(k,[r[0] for r in db.execute(f'select distinct {k} from fact order by {k}')],v,label)
                   for k,v,label in [('city',city,'City'),('grp',grp,'Assignment')])
    counts,level,mae,error=forecast(db,city,grp)
    output=''.join(f'<tr><th scope="row">{date_range(w)}</th><td>{level:,.2f}</td></tr>' for w in range(9,13))
    history=''.join(f'<tr><th scope="row">{date_range(i)}</th><td>{n:,}</td></tr>' for i,n in enumerate(counts,1))
    return f"""<main class="wrap"><a href="/">Dashboard</a><h1>Four-week night demand forecast</h1>
    <p>Expected delivered orders from midnight up to 04:00 IST. Each forecast uses all eight observed launch weeks to show history and the last four to estimate demand.</p>
    <form class="filters">{fields}<button>Update forecast</button></form>
    <h2>{4*level:,.0f} expected orders over four weeks</h2>
    <table><caption>Forecast if recent demand continues</caption><tr><th>Week (IST)</th><th>Expected orders</th></tr>{output}</table>
    <h2>Backtest and uncertainty</h2><p>The mean absolute error was {mae:,.2f} orders across four one-week predictions, each made from its preceding four weeks. In the single full-horizon backtest, weeks 1–4 predicted {sum(counts[:4]):,} orders for weeks 5–8. Actual demand was {sum(counts[4:]):,} (actual minus forecast {error:+,.0f}).</p>
    <p>Recent weekly demand ranged from {min(counts[-4:]):,} to {max(counts[-4:]):,}. This observed range describes variability. Eight weeks give too little evidence for a calibrated four-week prediction interval. The model assumes unchanged operating hours, capacity and fee policy. Holidays, closures or ending the waiver could change demand. Cancellations and unserved requests are outside the target.</p>
    <details><summary>Observed orders and calculation</summary><table><tr><th>Week (IST)</th><th>Delivered night orders</th></tr>{history}</table>
    <p>Arithmetic mean of the four most recent weekly counts, held flat for four weeks. Fractional expected counts preserve reconciliation across cities.</p><pre>{escape(HISTORY_SQL)}</pre></details></main>"""

# Full-match grammar avoids silently dropping unknown filters or mixing metrics.
METRICS=[
 (r'(?:how many |number of |total )?(?:delivered )?orders(?: were (?:placed|delivered))?', 'Delivered orders','count(id)','orders'),
 (r'(?:total |gross )?gmv','Gross GMV','sum(gmv)/100.0','INR'),
 (r'net gmv','Net GMV','sum(gmv-refund)/100.0','INR'),
 (r'aov|average order value','AOV','sum(gmv)/100.0/nullif(count(id),0)','INR'),
 (r'(?:contribution )?margin per order|cm(?:/| per )order|(?:loss|profit) per order','Contribution per order','sum(revenue-ridercost-packaging-fixedcost)/100.0/nullif(count(id),0)','INR'),
 (r'(?:total )?contribution(?: margin)?','Contribution','sum(revenue-ridercost-packaging-fixedcost)/100.0','INR'),
 (r'repeat rate','Repeat among selected buyers','100.0*sum(n>=2)/nullif(count(*),0)','%'),
 (r'on[ -]time (?:percentage|rate|percent)','On time','100.0*avg(ontime)','%'),
 (r'refund rate','Refunded share of GMV','100.0*sum(refund)/nullif(sum(gmv),0)','%')]
FIELDS={'city':('Bengaluru','Mumbai','Hyderabad','Gurugram'),'band':('day','night'),'grp':('control','free_delivery')}
def ask(db,question,previous=None,*,aggregates=None):
    q=' '.join(question.lower().strip(' ?!.').split()).replace('free delivery','free_delivery')
    if not q or len(q)>240: raise ValueError('Enter one question of up to 240 characters.')
    aliases={
        'net gmv by city':2,'rank cities by net gmv':2,'night share of orders':3,
        'night and day aov':4,'night and day on-time rate':5,'night and day margin per order':6,
        'which city has the lowest night margin per order':7,'which city loses the most per night order':7,'which city has the most negative contribution margin per night order':7,
        'how many duplicate rows were removed':10,'how many raw rows have utc timestamps':11,
        'night orders per assigned user':12,'what is the lift in night orders per assigned user':12}
    if q in aliases: q='q'+str(aliases[q])
    official=re.fullmatch(r'(?:q|question)\s*(1[0-2]|[1-9])',q)
    if official:
        if aggregates is not None:
            return aggregates.official[int(official[1])-1]
        title,sql=(ROOT/'answers.sql').read_text().strip().split('-- ')[int(official[1])].split('\n',1)
        cur=db.execute(sql)
        return {'title':title,'scope':'Official question · original question scope','columns':[c[0] for c in cur.description],'rows':cur.fetchall(),'sql':sql.strip(),'params':[],'context':None}
    follow=re.match(r'^(?:what about|how about|and)\b',q)
    active={}
    if follow:
        if not isinstance(previous,dict) or previous.get('metric') not in [m[1] for m in METRICS]:
            raise ValueError('Ask for a metric first, then use “What about Mumbai?” to change its filters.')
        active=dict(previous.get('filters',{}))
        q=q[follow.end():].strip()
    q=re.sub(r'\b(?:since launch|after launch)\b',' ',q)
    for key,values in FIELDS.items():
        matches=[v for v in values if re.search(r'\b'+v.lower()+r'\b',q)]
        if len(matches)>1: raise ValueError('Choose one value per filter.')
        if matches:
            active[key]=matches[0]
            q=re.sub(r'\b'+matches[0].lower()+r'\b',' ',q)
    weeks=re.findall(r'\b(?:launch )?week (\d+)\b',q)
    if weeks:
        if len(weeks)!=1 or weeks[0] not in map(str,range(1,9)): raise ValueError('Choose one observed launch week from 1 to 8.')
        active['week']=weeks[0]
        q=re.sub(r'\b(?:launch )?week \d+\b',' ',q)
    allowed={**FIELDS,'week':tuple(map(str,range(1,9)))}
    if any(k not in allowed or v not in allowed[k] for k,v in active.items()): raise ValueError('Invalid conversation filters.')
    q=re.sub(r"^(?:what(?: is| was| are| were|'s)|show me|show|tell me)\b",'',q.strip())
    q=' '.join(re.sub(r'\b(?:the|in|for|during|at|group|users|of the)\b',' ',q).split())
    metric=next((m for m in METRICS if (follow and not q and m[1]==previous['metric']) or (not follow and re.fullmatch(m[0],q))),None)
    if not metric: raise ValueError('Try one listed metric with an optional city, night/day, week or group. Use Q1 through Q12 for official questions.')
    _,label,expr,unit=metric
    where=' and '.join(f'{k}=?' for k in active) or '1'
    params=[int(v) if k=='week' else v for k,v in active.items()]
    source='fact where '+where
    if label=='Repeat among selected buyers':
        source='(select user,count(id) n from '+source+' and id is not null group by user)'
    sql='select '+expr+' as value from '+source
    row=(aggregates.metric(active,label),) if aggregates is not None else db.execute(sql,params).fetchone()
    return {'title':label,'scope':'Since launch · IST · '+(', '.join(active.values()) or 'all cities, bands, weeks and groups'),'columns':[unit],'rows':[row],'sql':sql,'params':params,'context':{'metric':label,'filters':active}}

CHAT="""<main class="wrap"><a href="/">Dashboard</a><h1>Ask the data</h1>
<p>Ask for delivered orders, gross or net GMV, AOV, contribution, margin per order, repeat rate, refund rate or on-time rate. Add a city, day/night, launch week or assignment. A new metric question starts a new selection. Follow up with “What about Mumbai?” to keep the metric and other filters.</p>
<p>For an official answer, type Q1 through Q12. Each reply includes its scope, SQL and bound values. This local chat uses a fixed question grammar.</p>
<form id="ask"><label>Question<input required maxlength="240" name="question" placeholder="What is night margin per order in Bengaluru?"></label><button>Ask</button></form>
<p>Try “How many night orders in week 8?”, “Q12”, or “Repeat rate for control”.</p>
<p role="status" id="status"></p><section aria-label="Conversation" id="conversation"></section>
<script src="/chat.js"></script></main>"""
