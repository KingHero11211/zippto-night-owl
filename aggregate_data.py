"""Build aggregate-only dashboard inputs from the private derived database."""
import itertools,json,sqlite3
from pathlib import Path
import bonus

ROOT=Path(__file__).resolve().parent
DIMENSIONS=('city','store','band','week','grp')
METRICS=('Delivered orders','Gross GMV','AOV','Contribution per order','Repeat among selected buyers','On time','Net GMV','Contribution','Refunded share of GMV')

class Aggregates:
    def __init__(self,path):
        data=json.loads(Path(path).read_text(encoding='utf8'))
        self.official=data['official']
        self.rows={tuple(row[:5]):dict(zip(METRICS,row[5:],strict=True)) for row in data['rows']}
        self.values={k:sorted({key[i] for key in self.rows if key[i]},key=int if k=='week' else str) for i,k in enumerate(DIMENSIONS)}
    def get(self,selection):
        return self.rows.get(tuple(str(selection.get(k,'')) for k in DIMENSIONS))
    def metric(self,selection,label):
        row=self.get(selection)
        return row[label] if row else (0 if label=='Delivered orders' else None)
    def stores(self,selection):
        # Store IDs identify one city. City totals and all-city totals were aggregated separately.
        result={}
        for city,store,b,w,g in self.rows:
            if store and (not selection['city'] or city==selection['city']) and (b,w,g)==tuple(selection[k] for k in ('band','week','grp')):
                result[store]=dict(selection,city=city,store=store)
        return result

def export():
    db=sqlite3.connect((ROOT/'night.sqlite').as_uri()+'?mode=ro',uri=True)
    rows=[]
    for geo in [(),('city',),('city','store')]:
        for mask in itertools.product([False,True],repeat=3):
            dims=geo+tuple(k for k,on in zip(('band','week','grp'),mask) if on)
            prefix=''.join(k+',' for k in dims)
            keys=','.join('cast('+k+' as text)' if k in dims else "''" for k in DIMENSIONS)
            sql=f"""with buyers as (
                select {prefix}user,count(id) n,sum(gmv) g,sum(refund) r,sum(ontime) t,
                sum(revenue-ridercost-packaging-fixedcost) cm
                from fact group by {prefix}user)
                select {keys},sum(n),sum(g)/100.,sum(g)/100./sum(n),sum(cm)/100./sum(n),
                100.*sum(n>=2)/count(user),100.*sum(t)/sum(n),sum(g-r)/100.,
                sum(cm)/100.,100.*sum(r)/sum(g) from buyers"""
            if dims: sql+=' group by '+','.join(dims)
            rows.extend(db.execute(sql))
    payload={'dimensions':DIMENSIONS,'metrics':METRICS,'rows':sorted(rows),'official':[bonus.ask(db,f'Q{i}') for i in range(1,13)]}
    (ROOT/'public_metrics.json').write_text(json.dumps(payload,allow_nan=False,separators=(',',':')),encoding='utf8')
    print(len(rows),'aggregate rows')
if __name__=='__main__': export()
