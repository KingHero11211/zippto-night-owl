"""Run with Python 3.11+. Rebuilds the derived database from the read-only archive."""
from pathlib import Path
import csv, io, json, sqlite3, zipfile, hashlib
from collections import Counter
from datetime import datetime,timedelta
from decimal import Decimal
import os
os.chdir(Path(__file__).resolve().parent)
archive, = Path('..').glob('*.zip')
z=zipfile.ZipFile(archive)
def rows(name):
    return csv.DictReader(io.TextIOWrapper(z.open(name+'.csv'),encoding='utf8'))
db=sqlite3.connect('night.sqlite')
def run(sql,*args): return db.execute(sql,args)
def one(sql): return run(sql).fetchone()[0]
def ist(s):
    t=datetime.fromisoformat(s)
    if s.endswith('Z'): t=t.replace(tzinfo=None)+timedelta(hours=5,minutes=30)
    return t
def cents(v): return int(Decimal(str(v))*100)
def build():
    with db:
        db.execute("begin immediate")
        rebuild_tables()

def rebuild_tables():
    audit=Counter()
    for table, in run("select name from sqlite_master where type='table'").fetchall(): run('drop table '+table)
    for name in ['customers','stores','riders','experiment_assignment','cost_rider_by_hour']:
        data=rows(name)
        cols=data.fieldnames
        run(f"create table {name} ({cols[0]} text primary key,"+','.join(cols[1:])+')')
        db.executemany(f"insert into {name} values ("+','.join('?'*len(cols))+')',(tuple(r.values()) for r in data))
    cities={r[0]:r[1] for r in run('select store_id,city from stores')}
    aliases={'Bangalore':'Bengaluru','BLR':'Bengaluru','Bombay':'Mumbai','Gurgaon':'Gurugram','Hyd':'Hyderabad'}
    run('create table orders(id text primary key,user,store,rider,city,ts,week,hour,band,gmv,discount,fee,ontime)')
    run('create table refunds(id text primary key,parent,amount)')
    seen={}
    for r in rows('orders'):
        audit['raw']+=1
        s=r['created_at']
        audit['UTC raw']+=s.endswith('Z')
        assert s.endswith('Z')==(r['source_system']=='legacy_pos')
        key=r['order_id']
        fingerprint=hashlib.sha256(repr((tuple(v for k,v in r.items() if k not in ("city","created_at","source_system")),ist(s),aliases.get(r["city"],r["city"].strip().title()))).encode()).digest()
        if key in seen:
            assert seen[key]==fingerprint
            audit['duplicate']+=1
            continue
        seen[key]=fingerprint
        if r['is_test']=='True':
            audit['test after dedup']+=1
            continue
        city=cities[r['store_id']]
        assert aliases.get(r['city'],r['city'].strip().title())==city
        if city!=r['city']: audit['normalize '+repr(r['city'])]+=1
        if r['status']=='CANCELLED':
            audit['cancelled']+=1
            continue
        g=cents(r['gmv'])
        if r['status']=='REFUNDED':
            assert key.endswith('-R') and g<0
            run('insert into refunds values (?,?,?)',key,key[:-2],-g)
            audit['refund ledger']+=1
            continue
        t=ist(s)
        assert r['status']=='DELIVERED' and g>=0
        run('insert into orders values (?,?,?,?,?,?,?,?,?,?,?,?,?)',key,r['customer_id'],r['store_id'],r['rider_id'],city,t.isoformat(),(t-datetime(2026,9,28)).days//7+1,t.hour,'night' if t.hour<4 else 'day',g,cents(r['discount']),cents(r['delivery_fee']),int(float(r['delivered_minutes'])<=int(r['promised_minutes'])))
        audit['delivered']+=1
    cost=json.loads(z.read('cost_sheet.json'))
    schema=Path('economics.sql').read_text().replace('$margin',str(cost['gross_margin_on_goods'])).replace('$pack',str(cents(cost['packaging_cost_per_order']))).replace('$fixed',str(cents(cost['night_store_cost_per_store_per_night_inr'])))
    statement=''
    for line in schema.splitlines(keepends=True):
        statement+=line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement=''
    assert not statement.strip()
    audit['unmatched refunds excluded']=one('select count(*) from refunds left join orders on parent=orders.id where orders.id is null')
    audit['empty store nights']=one('select count(*) from nights where n=0')
    run('create table audit(issue primary key,n)')
    db.executemany('insert into audit values (?,?)',audit.items())
    print(audit)
if __name__=='__main__': build()
