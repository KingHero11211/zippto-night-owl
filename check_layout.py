"""Optional Windows layout checks using existing Chromium and websocket-client.
Run python check_layout.py PATH_TO_CHROME. No downloads or browser profile reuse.
"""
import json, subprocess, sys, time, tempfile, sqlite3
from pathlib import Path
from threading import Thread
from urllib.request import build_opener,ProxyHandler
import websocket
import dashboard as app

def luminance(rgb):
    channels=[int(x)/255 for x in rgb.removeprefix('rgb(').removesuffix(')').split(',')]
    linear=[v/12.92 if v<=0.04045 else ((v+.055)/1.055)**2.4 for v in channels]
    return sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))

class Quiet(app.Handler):
    def log_message(self,*args): pass

def test(chrome):
    server=app.ThreadingHTTPServer(('127.0.0.1',0),Quiet)
    Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    with tempfile.TemporaryDirectory() as profile:
        proc=subprocess.Popen([chrome,'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            portfile=Path(profile)/'DevToolsActivePort'
            deadline=time.monotonic()+20
            while not portfile.exists() and time.monotonic()<deadline: time.sleep(.1)
            port=portfile.read_text().splitlines()[0]
            client=build_opener(ProxyHandler({}))
            tabs=json.load(client.open(f'http://127.0.0.1:{port}/json/list'))
            ws=websocket.create_connection(next(t for t in tabs if t['type']=='page')['webSocketDebuggerUrl'],suppress_origin=True,timeout=20)
            seq=0
            def call(method,**params):
                nonlocal seq
                seq+=1
                ws.send(json.dumps(dict(id=seq,method=method,params=params)))
                while True:
                    msg=json.loads(ws.recv())
                    if msg.get('id')==seq:
                        assert 'error' not in msg,msg
                        return msg.get('result',{})
            def js(expression):
                r=call('Runtime.evaluate',expression=expression,returnByValue=True)
                assert 'exceptionDetails' not in r,r
                return r['result'].get('value')
            def wait(condition):
                end=time.monotonic()+15
                while time.monotonic()<end:
                    if js('Boolean('+condition+')'): return
                    time.sleep(.05)
                raise AssertionError((condition,js('document.body.innerText.slice(0,600)')))
            def open_view(query):
                call('Page.navigate',url=origin+'/'+query)
                wait("document.readyState==='complete' && document.querySelector('#stores [role=img],#stores .empty')")
            open_view('')
            for width in [320,390,768,1024,1440]:
                call('Emulation.setDeviceMetricsOverride',width=width,height=900,deviceScaleFactor=1,mobile=False)
                wait(f'innerWidth==={width}')
                time.sleep(.15)
                info=js("""(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,
                stores:document.querySelectorAll('.detail tbody tr').length,weeks:document.querySelectorAll('.weekly tbody tr').length,
                plots:document.querySelectorAll('[role=img]').length,font:getComputedStyle(document.querySelector('.axis')).fontSize,
                bounds:[...document.querySelectorAll('.plot b,.head strong,.axis span')].every(e=>{let r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1}),
                labels:[...document.querySelectorAll('.plot b')].every(e=>e.scrollWidth<=e.clientWidth+1)}))()""")
                assert info['scroll']<=width and info['bounds'] and info['labels'] and info['stores']==28 and info['weeks']==8 and info['plots']==3 and info['font']=='16px',info
                print('Layout',width,'PASS',flush=True)
            for theme in ['light','dark']:
                call('Emulation.setEmulatedMedia',features=[dict(name='prefers-color-scheme',value=theme)])
                colors=js("""(()=>{let s=getComputedStyle(document.documentElement), e=document.createElement('div');
                document.body.append(e);let out={};for(let k of ['ink','mute','neg','pos','bar','card','bg','field']){e.style.color=s.getPropertyValue('--'+k);out[k]=getComputedStyle(e).color}e.remove();return out})()""")
                lum={k:luminance(v) for k,v in colors.items()}
                def contrast(a,b): return (max(lum[a],lum[b])+.05)/(min(lum[a],lum[b])+.05)
                low=min(contrast(f,b) for f in ('ink','mute','neg') for b in ('card','bg'))
                assert low>=4.5 and min(contrast(f,'card') for f in ('pos','bar','field'))>=3
                print(theme,'minimum checked text contrast',round(low,2))
            def key(k,code):
                for typ in ('keyDown','keyUp'): call('Input.dispatchKeyEvent',type=typ,key=k,code=k,windowsVirtualKeyCode=code)
            key('Tab',9)
            assert js('document.activeElement.className')=='skip'
            key('Tab',9)
            assert js("document.activeElement.name")=='city'
            call('Input.dispatchKeyEvent',type='keyDown',key='b',code='KeyB',windowsVirtualKeyCode=66,text='b')
            call('Input.dispatchKeyEvent',type='keyUp',key='b',code='KeyB',windowsVirtualKeyCode=66)
            assert js('document.activeElement.value')=='Bengaluru'
            for i in range(4): key('Tab',9)
            assert js('document.activeElement.tagName')=='BUTTON'
            call('Input.dispatchKeyEvent',type='keyDown',key='Enter',code='Enter',windowsVirtualKeyCode=13,text='\r')
            call('Input.dispatchKeyEvent',type='keyUp',key='Enter',code='Enter',windowsVirtualKeyCode=13)
            wait("location.search.includes('city=Bengaluru') && document.readyState==='complete'")
            open_view('?city=Bengaluru&band=night')
            assert js("document.querySelectorAll('.detail tbody tr').length")==4
            names=[n.get('name',{}).get('value','') for n in call('Accessibility.getFullAXTree')['nodes']]
            assert all(any(label in n for n in names) for label in ['Dashboard filters','City','Launch week','Skip to results','SBEN00','Exact values by store'])
            assert js("document.querySelector('#summary').textContent").endswith('₹1.77')
            js("const f=document.querySelector('form[action=\"/store\"]');f.elements.store.value='SBEN02';f.requestSubmit()")
            wait("location.pathname==='/store' && document.querySelector('h1')?.textContent==='Store SBEN02'")
            assert js("document.querySelectorAll('tbody tr').length")==8
            assert js("Array.from(document.querySelectorAll('tbody td[data-label=Orders]')).reduce((s,c)=>s+Number(c.textContent),0)")==2494
            open_view('?band=day')
            assert js("Array.from(document.querySelectorAll('.detail tr td:last-child')).every(x=>x.textContent==='Gain')")
            open_view('?city=Hyderabad&band=night&week=8&sort=cm')
            assert js("Array.from(document.querySelectorAll('.detail tr td:last-child')).every(x=>x.textContent==='Loss')")
            assert js("document.querySelectorAll('.weekly tbody tr').length")==1
            # Restricted fixture copies actual rows and creates a genuinely empty intersection.
            fixture=sqlite3.connect(':memory:',check_same_thread=False)
            fixture.execute('attach database ? as source',(str(app.ROOT/'night.sqlite'),))
            fixture.execute("""create table fact as select * from source.fact where
                (store='SBEN00' and band='night') or (store='SHYD00' and band='day')""")
            app.db=fixture
            open_view('?city=Bengaluru&band=night')
            assert js("document.querySelectorAll('.detail tbody tr').length")==1
            open_view('?city=Bengaluru&band=day')
            assert js("document.querySelector('#summary').textContent")=='No matching delivered orders'
            assert js("document.querySelectorAll('[role=img]').length")==0
            assert js("document.querySelectorAll('article b')[3].textContent")=='No data'
            fixture.execute('drop table fact')
            fixture.execute('detach database source')
            call('Page.navigate',url=origin+'/?band=night')
            wait("document.querySelector('[role=alert]')?.textContent.includes('query failed')")
            ws.close()
            print('Keyboard, accessibility tree, single store, mixed, gain, loss, empty and query failure passed.')
        finally:
            proc.terminate();proc.wait()
            server.shutdown();server.server_close()
if __name__=='__main__': test(sys.argv[1])


