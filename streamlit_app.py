"""Streamlit submission entry point. Requires only the aggregate release inputs."""
from pathlib import Path
import streamlit as st
import bonus
from aggregate_data import Aggregates,METRICS

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Zippto Night Owl',layout='wide')
@st.cache_resource
def load():
    return Aggregates(ROOT/'public_metrics.json')
data=load()
st.title('Zippto Night Owl')
st.caption('Delivered orders · 28 September to 22 November 2026 · IST')
page=st.radio('View',['Dashboard','Forecast','Ask the data','Report and CFO memo','AI judgment'],horizontal=True)
def filter_box(container,key,label):
    return container.selectbox(label,['',*data.values[key]],format_func=lambda v:v or 'All',key=page+key)
def weekly(params):
    weeks=[params['week']] if params.get('week') else data.values['week']
    return [{'Launch week':w,**row} for w in weeks if (row:=data.get(dict(params,week=w)))]
def table_rows(rows,key):
    return [{k:r[k] for k in (key,*METRICS[:6])} for r in rows]
if page=='Dashboard':
    cols=st.columns(4)
    params={k:filter_box(c,k,label) for c,k,label in zip(cols,['city','band','week','grp'],['City','Hour band','Launch week','Assignment'])}
    row=data.get(params)
    if row:
        cm=row['Contribution per order']
        st.subheader(f'Each order {"loses" if cm<0 else "contributes"} ₹{abs(cm):,.2f}')
        for i,(label,name) in enumerate(zip(['Orders','GMV (₹)','AOV (₹)','CM/order (₹)','Repeat (%)','On time (%)'],METRICS)):
            if i%3==0: tiles=st.columns(3)
            tiles[i%3].metric(label,f'{row[name]:,}' if i==0 else f'{row[name]:,.2f}')
        stores=data.stores(params)
        ordering=st.selectbox('Sort stores by',['Store ID','CM per order, lowest first','Orders, highest first'])
        details=[{'Store':s,**data.get(p)} for s,p in stores.items()]
        details.sort(key=lambda r:r['Contribution per order'] if ordering.startswith('CM') else -r['Delivered orders'] if ordering.startswith('Orders') else r['Store'])
        st.subheader('Margin by store')
        st.caption('Height shows contribution per order in rupees. Width scales with delivered volume. Exact values and gain/loss labels follow.')
        chart=[{'Store':r['Store'],'CM':r['Contribution per order'],'Orders':r['Delivered orders']} for r in details]
        st.vega_lite_chart({'data':{'values':chart},'mark':'bar','encoding':{'x':{'field':'Store','type':'nominal','sort':None},'y':{'field':'CM','type':'quantitative','title':'CM per order (₹)','scale':{'zero':True}},'size':{'field':'Orders','type':'quantitative','scale':{'zero':True,'range':[0,20]},'legend':None},'color':{'condition':{'test':'datum.CM < 0','value':'#a93222'},'value':'#0e6b55'}}},width='stretch')
        grid=table_rows(details,'Store')
        for r in grid: r['Result']='Loss' if r['Contribution per order']<0 else 'Gain' if r['Contribution per order']>0 else 'Break-even'
        st.dataframe(grid,hide_index=True)
        st.subheader('Launch weeks')
        weeks=weekly(params)
        c1,c2=st.columns(2)
        c1.bar_chart(weeks,x='Launch week',y='Delivered orders')
        c2.bar_chart(weeks,x='Launch week',y='Contribution per order')
        st.dataframe(table_rows(weeks,'Launch week'),hide_index=True)
        store=st.selectbox('Drill down to store',list(stores))
        st.caption(f'{store} · weekly results under the selected filters')
        st.dataframe(table_rows(weekly(stores[store]),'Launch week'),hide_index=True)
    else: st.info('No matching deliveries.')
elif page=='Forecast':
    city=filter_box(st,'city','City')
    grp=filter_box(st,'grp','Assignment')
    history=[data.metric(dict(city=city,grp=grp,week=w,band='night'),'Delivered orders') for w in data.values['week']]
    _,level,mae,error=bonus.forecast_counts(history)
    st.metric('Four-week night deliveries',f'{4*level:,.0f}')
    st.dataframe([{'Week (IST)':bonus.date_range(w),'Expected orders':level} for w in range(9,13)],hide_index=True)
    st.write(f'Last four observed counts: {history[-4:]}. Rolling one-week mean absolute error: {mae:,.3f}. Four-week holdout error (actual minus forecast): {error:+,.0f}.')
    st.caption('Assumes recent fee policy, enabled stores and capacity continue. The eight observed weeks are insufficient for a calibrated four-week prediction interval.')
elif page=='Ask the data':
    st.write('Try “night margin per order in Bengaluru”, “What about Mumbai?” or Q1 through Q12. New metric questions start with all launch deliveries.')
    history=st.session_state.setdefault('conversation',[])
    question=st.chat_input('Question about the data',max_chars=240)
    if question:
        try:
            reply=bonus.ask(None,question,st.session_state.get('context'),aggregates=data)
            st.session_state.context=reply['context']
        except ValueError as e: reply={'error':str(e)}
        history.append((question,reply))
    for question,reply in history:
        st.chat_message('user').text(question)
        with st.chat_message('assistant'):
            if 'error' in reply: st.info(reply['error'])
            else:
                st.write(reply['title']);st.caption(reply['scope'])
                st.dataframe([dict(zip(reply['columns'],r)) for r in reply['rows']],hide_index=True)
                with st.expander('Source query used to compute these aggregates'):
                    st.code(reply['sql'],language='sql');st.write(reply['params'])
elif page=='AI judgment':
    st.markdown((ROOT/'report.md').read_text(encoding='utf8').split('## AI judgment')[-1])
else:
    st.markdown((ROOT/'report.md').read_text(encoding='utf8'))
