"""Local report and dashboard. Monetary values come from the audited fact table."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from html import escape
from pathlib import Path
import bonus
import json
import sqlite3

ROOT = Path(__file__).resolve().parent
db = sqlite3.connect((ROOT/'night.sqlite').as_uri()+'?mode=ro', uri=True, check_same_thread=False)
db.execute('pragma query_only=on')
filter_labels = {'city':'City','band':'Hour band','week':'Launch week','grp':'Experiment assignment'}
labels = ['Orders','Gross GMV (INR)','AOV (INR)','CM/order (INR)','Repeat (%)','On time (%)']
metrics = """count(id),sum(gmv)/100.,sum(gmv)/100./count(id),
sum(revenue-ridercost-packaging-fixedcost)/100./count(id),
100.*count(distinct case when purchases>=2 then user end)/count(distinct user),100.*avg(ontime)"""

def options():
    return {key:[str(v) for v, in db.execute(f'select distinct {key} from fact order by {key}')]
            for key in filter_labels}

def summary(params, detail=False, *, weekly=False):
    selected={k:v for k,v in params.items() if k in (*filter_labels,"store") and v}
    where=' and '.join('cast('+k+' as text)=?' for k in selected) or '1'
    group='store' if detail else 'week' if weekly else None
    partition='user' if group is None else group+',user'
    sql=f'with selected as (select *,count(id) over(partition by {partition}) purchases from fact where {where}) select '
    sql+=(group+',' if group else '')+metrics+' from selected'
    if group: sql+=' group by '+group+' order by '+group
    return db.execute(sql,list(selected.values())).fetchall()

def display(x):
    if x is None: return 'No data'
    return f'{x:,.2f}' if isinstance(x,float) else str(x)

def result(cm):
    if cm is None: return 'No data'
    return 'Loss' if cm<0 else 'Gain' if cm>0 else 'Break-even'

def option(value,label,active):
    return f'<option value="{escape(value,quote=True)}"'+(' selected' if active else '')+'>'+escape(label)+'</option>'

def table(rows,first,weekly=False):
    names=['Orders','CM/order (INR)'] if weekly else labels
    if not rows: return '<p class="empty">No matching '+('weeks' if weekly else 'stores')+'.</p>'
    header=''.join(f'<th scope="col">{name}</th>' for name in [first,*names,'Result'])
    body=[]
    for row in rows:
        values=[row[1],row[4]] if weekly else row[1:]
        cells=''.join(f'<td data-label="{name}">{display(v)}</td>' for name,v in zip(names,values))
        body.append(f'<tr><th scope="row">{escape(str(row[0]))}</th>{cells}<td data-label="Result">{result(row[4])}</td></tr>')
    return (f'<div class="panel {"weekly" if weekly else "detail"}"><table role="table"><caption>Exact values by {first.lower()}</caption>'
            f'<thead><tr>{header}</tr></thead><tbody>'+''.join(body)+'</tbody></table></div>')

def drilldown(params):
    selected={k:params[k] for k in (*filter_labels,'store') if params.get(k)}
    if not selected.get('store'): raise ValueError('Choose a store.')
    rows=summary(selected,weekly=True)
    return ('<main class="wrap"><a href="/?'+escape(bonus.urlencode({k:v for k,v in selected.items() if k!='store'}))+'">Back to filtered dashboard</a>'
            +'<h1>Store '+escape(selected['store'])+'</h1><p>'+escape(' · '.join(v for k,v in selected.items() if k!='store') or 'All launch deliveries')+'</p>'
            +table(rows,'Launch week')+'</main>')

def render(params):
    choices=options()
    active={k:params.get(k,'') for k in choices}
    fields=[]
    for key,values in choices.items():
        if active[key] and active[key] not in values: raise ValueError('Unknown filter selection.')
        items=option('','All',not active[key])+''.join(option(v,v,v==active[key]) for v in values)
        fields.append(f'<label>{filter_labels[key]}<select name="{key}">{items}</select></label>')
    kpis=summary(active)[0]
    stores=summary(active,True)
    weeks=summary(active,weekly=True)
    sort=params.get('sort','id')
    sorts={'id':'Store ID','cm':'CM per order, lowest first','orders':'Orders, highest first'}
    if sort not in sorts: raise ValueError('Unknown store sort.')
    if sort=='cm': stores.sort(key=lambda r:(r[4] is None,r[4] or 0,r[0]))
    if sort=='orders': stores.sort(key=lambda r:(-r[1],r[0]))
    cm=kpis[3]
    headline='No matching delivered orders' if cm is None else (
        f'Each order loses ₹{abs(cm):,.2f}' if cm<0 else f'Each order contributes ₹{cm:,.2f}' if cm>0 else 'Orders break even')
    tiles=[]
    for i,(label,v) in enumerate(zip(labels,kpis)):
        meter=f'<div class="meter" aria-hidden="true"><i style="width:{v}%"></i></div>' if i>=4 and v is not None else ''
        tiles.append(f'<article class="kpi">{label}<b class="value">{display(v)}</b>{meter}</article>')
    payload={'stores':[{'id':r[0],'orders':r[1],'cm':r[4]} for r in stores],
             'weeks':[{'label':f'W{r[0]}','orders':r[1],'cm':r[4]} for r in weeks]}
    return f"""
<a href="#summary" class="skip">Skip to results</a>
<header><div class="wrap"><strong>Zippto Night Owl</strong><p>Delivered orders · 28 Sep to 22 Nov 2026 · IST</p>
<div class="clock" aria-hidden="true">{'<i></i>'*24}</div></div></header>
<main class="wrap"><form id="filters" class="filters" aria-label="Dashboard filters">{''.join(fields)}
<button>Apply filters</button><a class="reset" href="/">Reset filters</a></form><p id="status" role="status"></p>
<h1 id="summary" tabindex="-1">{headline}</h1><p class="mute">Night covers midnight up to 04:00 IST. Store operating costs are included.</p>
<section class="kpis" aria-label="Summary">{''.join(tiles)}</section>
<h2>Margin by store</h2><p>Height shows contribution margin per order. Width shows orders relative to the busiest store in this selection.</p>
<p class="key"><span><i></i>Gain · solid, above ₹0</span><span><i class="loss"></i>Loss · striped, below ₹0</span></p>
<label class="sort">Sort stores by<select id="sort" name="sort" form="filters" data-applied="{sort}">
{''.join(option(k,v,k==sort) for k,v in sorts.items())}</select></label><div class="panel" id="stores"></div>
<h2>Store detail</h2>{table(stores,'Store')}<p class="mute">Repeat counts buyers with at least two orders in the selection. Each store uses its own buyers.</p>
<form action="/store" class="filters"><label>Store drill-down<select name="store">{''.join(option(r[0],r[0],False) for r in stores)}</select></label>
{''.join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k,v in active.items() if v)}<button>View store by week</button></form>
<div class="pair"><section><h2>Orders by launch week</h2><div class="panel" id="wo"></div></section>
<section><h2>CM per order by launch week</h2><div class="panel" id="wc"></div></section></div>
{table(weeks,'Launch week',True)}
<h2>Explore the data</h2><p><a href="/forecast?{escape(bonus.urlencode({k:active[k] for k in ("city","grp") if active[k]}))}">Four-week night demand forecast</a> · <a href="/ask">Ask the data</a></p>
<footer><a href="/report">Queries and analysis</a><a href="/memo">CFO memo</a><a href="/guide">Definitions and walkthrough</a></footer></main>
<script type="application/json" id="chart-data">{json.dumps(payload).replace('<',chr(92)+'u003c')}</script><script src="/charts.js"></script>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url=urlsplit(self.path)
        assets={'/dashboard.css':'text/css','/charts.js':'text/javascript','/chat.js':'text/javascript'}
        if url.path in assets:
            self.respond(200,assets[url.path],(ROOT/url.path[1:]).read_bytes())
            return
        docs={'/report':'report.md','/memo':'memo.md','/guide':'README.md'}
        status=200
        if url.path in docs:
            body='<main class="wrap"><a href="/">Dashboard</a><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape((ROOT/docs[url.path]).read_text(encoding='utf-8-sig'))+'</pre></main>'
        elif url.path=='/ask':
            body=bonus.CHAT
        elif url.path in ('/','/forecast','/store'):
            try:
                params={k:v[0] for k,v in parse_qs(url.query).items()}
                if url.path=='/store': body=drilldown(params)
                elif url.path=='/forecast': body=bonus.forecast_page(db,params)
                else: body=render(params)
            except (ValueError,sqlite3.Error) as e:
                status=400 if isinstance(e,ValueError) else 500
                body='<main class="wrap"><h1>Unable to load selection</h1><p role="alert">'+('Unknown selection.' if status==400 else 'The local database query failed.')+'</p><a href="/">Reset filters</a></main>'
        else:
            self.send_error(404)
            return
        page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Zippto Night Owl</title><link rel="stylesheet" href="/dashboard.css"></head><body>'+body+'</body></html>'
        self.respond(status,'text/html',page.encode())

    def do_POST(self):
        if self.path!='/ask':
            self.send_error(404)
            return
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<=4096: raise ValueError('Invalid request length.')
            payload=json.loads(self.rfile.read(length))
            if not isinstance(payload,dict) or not isinstance(payload.get('question'),str):
                raise ValueError('Enter a question.')
            result=bonus.ask(db,payload['question'],payload.get('context'))
            status=200
        except (ValueError,TypeError):
            result={'error':'Choose a listed metric and one value per filter, or ask Q1 to Q12. A follow-up needs a previous metric answer.'}
            status=400
        except sqlite3.Error:
            result={'error':'The local database query failed.'}
            status=500
        self.respond(status,'application/json',json.dumps(result).encode())

    def respond(self,status,mime,data):
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__=='__main__':
    print('Open http://127.0.0.1:8765',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
