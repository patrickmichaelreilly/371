"""Drives the published app in headless Chromium at phone size.

    dotnet publish src/Chorales.Web -c Release -o publish
    pip install playwright && playwright install chromium
    python tests/smoke.py [screenshot folder]

Set CHROMIUM to use a browser of your own. Prints one line per check; exits 1 if any failed.
"""
import asyncio, functools, http.server, json, os, re, sys, tempfile, threading
from pathlib import Path
from playwright.async_api import async_playwright

SITE = Path(__file__).resolve().parent.parent / 'publish/wwwroot'
O = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
threading.Thread(target=server.serve_forever, daemon=True).start()
U = f'http://127.0.0.1:{server.server_port}/'
bad = 0


def ok(name, passed, detail=''):
    global bad
    bad += not passed
    print('ok  ' if passed else 'FAIL', name, detail, flush=True)


GEO='''()=>{const q=s=>[...document.querySelectorAll(s)],r=e=>e.getBoundingClientRect();
const b=q('.blank .what').map(r),t=q('.blank .tick').map(r),st=r(document.querySelector('#staff svg'));let over=0,cross=0,rows=new Set();
b.forEach((x,i)=>{rows.add(Math.round(x.top-t[i].top));for(let j=i+1;j<Math.min(b.length,i+10);j++){const y=b[j];if(Math.abs(x.top-y.top)<5&&y.left<x.right-.5&&x.left<y.right-.5)over++;}
 for(let j=Math.max(0,i-9);j<Math.min(b.length,i+10);j++)if(j!=i&&t[i].bottom>b[j].bottom&&t[i].left>b[j].left+.5&&t[i].left<b[j].right-1.5)cross++;});
const sc=document.querySelector('#scroller'),R=r(sc),S=document.querySelector('.blank.sel .what');
return {n:b.length,w:Math.round(st.width),h:Math.round(st.height),rows:rows.size,over,cross,low:Math.round(Math.max(...b.map(x=>x.bottom))-R.bottom),
 inc:t.every((x,i)=>!i||x.left>t[i-1].left),sel:S?Math.round(r(S.parentNode).left):null,cur:Math.round(r(document.querySelector('#cursor')).left)}}'''
async def ready(p):
    await p.wait_for_selector('.blank.sel .what, #staff svg g.note',timeout=40000); await p.wait_for_timeout(900)
async def slide(p,v,step='input'):
    await p.evaluate('''v=>{const s=document.getElementById('space');s.value=v;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}))}''',str(v))
async def pick(p,what):
    await p.tap('#pick'); row=p.locator(f'.piece[data-piece="{what}"]')
    if ':' in what: await p.get_by_role('tab',name='Violin' if what<'s:bwv1007' else 'Cello').tap()
    elif await p.locator('#sought').count()==0: await p.get_by_role('tab',name='Chorales').tap()
    await row.tap(); await p.wait_for_timeout(300)
async def page(ctx,errs):
    p=await ctx.new_page(); p.on('pageerror',lambda e:errs.append(str(e))); p.on('console',lambda m:errs.append(m.text) if m.type=='error' else None); return p
async def newctx(b,h=844,**k):
    return await b.new_context(viewport={'width':390,'height':h},device_scale_factor=2,has_touch=True,is_mobile=True,service_workers=k.get('sw','block'))
async def spacing(b):
    e=[];c=await newctx(b);p=await page(c,e);t=asyncio.get_event_loop().time();await p.goto(U);await ready(p);print('ready after',round(asyncio.get_event_loop().time()-t,1))
    ws=[]
    for i in range(3):
        if i: await p.locator('.blank').nth(20*i).locator('.what').tap(); await p.wait_for_timeout(700)
        for v in (0,25,50,75,100,50):
            a=(await p.evaluate(GEO))['sel']; await slide(p,v); await p.wait_for_timeout(450); g=await p.evaluate(GEO)
            if i==0: ws.append(g['w']); await p.screenshot(path=f'{O}/new{v}.png')
            if i==1: ok(f'spacing {v} keeps the chord in place',abs(a-g['sel'])<=2 and abs(g['cur']-g['sel'])<=2,f"{a}->{g['sel']}")
            if i==0: ok(f'spacing {v}',g['over']==0 and g['cross']==0 and g['inc'],json.dumps(g))
    ok('slider widens',ws[0]<ws[1]<ws[2]<ws[3]<ws[4] and ws[2]==ws[5],ws)
    await slide(p,50); await p.wait_for_timeout(500); a=await p.evaluate(GEO)
    await p.evaluate("(()=>{const s=document.getElementById('space');s.value=80;s.dispatchEvent(new Event('input',{bubbles:true}))})()"); d=await p.evaluate(GEO); await p.wait_for_timeout(500); z=await p.evaluate(GEO)
    ok('drag stretches at once and settles near',a['w']<d['w'] and abs(d['w']/z['w']-1)<.06 and abs(a['sel']-d['sel'])<=2 and abs(d['sel']-z['sel'])<=2 and d['h']==a['h'],[a['w'],d['w'],z['w'],a['sel'],d['sel'],z['sel']])
    cdp=await c.new_cdp_session(p); await cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
    ts=await p.evaluate('''async()=>{const o=[],s=document.getElementById('space');for(const v of [40,41,42,43,44,45]){const t=performance.now();s.value=v;s.dispatchEvent(new Event('input',{bubbles:true}));document.body.offsetHeight;o.push(Math.round(performance.now()-t))}return o}''')
    print('one slider step at a quarter speed, ms:',ts); ok('no errors',not e,e); await c.close()
async def game(b):
    e=[];c=await newctx(b);p=await page(c,e)
    await p.goto(U); await p.evaluate('''()=>{localStorage.setItem('prog:1','{"r":{"0":true,"1":false},"a":{"0":1,"1":2}}');localStorage.setItem('riem','1')}'''); await p.reload(); await ready(p)
    ok('old progress opens',await p.inner_text('#mprog')=='2/60' and await p.locator('.blank.ok').count()==1 and await p.locator('.blank.revealed').count()==1)
    ok('starts at first unanswered',await p.evaluate("[...document.querySelectorAll('.blank')].findIndex(b=>b.classList.contains('sel'))")==2)
    for _ in range(2):
        await p.locator('.prow button',has_text=re.compile('^VII$')).tap(); await p.tap('#enterbtn'); await p.wait_for_timeout(150)
    ok('second miss reveals',await p.locator('.blank.revealed').count()==2, await p.inner_text('#pmsg')); await p.wait_for_timeout(1500)
    # all answers in, from the data
    ans=await p.evaluate('''async()=>{const r=await fetch('chorales/005.json.gz');const s=new Response((await r.blob()).stream().pipeThrough(new DecompressionStream('gzip')));const d=await s.json();return d.events.length}''')
    await p.evaluate('n=>localStorage.setItem("prog:5",JSON.stringify({r:Object.fromEntries([...Array(n).keys()].map(i=>[i,i%4>0])),a:{}}))',ans)
    await pick(p,'5'); await p.wait_for_timeout(1500); await slide(p,50); await p.wait_for_timeout(300)
    for v in (50,25,0):
        await slide(p,v); await p.wait_for_timeout(600); await p.evaluate("document.querySelector('#scroller').scrollLeft=600"); await p.wait_for_timeout(100)
        g=await p.evaluate(GEO); ok(f'chorale 5 answered, spacing {v}',g['over']==0 and g['cross']<=1,json.dumps(g)); await p.screenshot(path=f'{O}/full{v}.png')
    ok('complete',await p.inner_text('#pmsg')=='Chorale complete.')
    await p.tap('#resetbtn'); await p.wait_for_timeout(500); ok('reset',(await p.inner_text('#mprog')).startswith('0/'))
    await p.tap('#playbtn'); await p.wait_for_timeout(2500); x=await p.evaluate("document.querySelector('#scroller').scrollLeft"); await slide(p,60); await p.wait_for_timeout(1500); y=await p.evaluate("document.querySelector('#scroller').scrollLeft")
    ok('plays, follows, survives respacing',y>x and await p.inner_text('#playbtn')=='■',f'{x}->{y}'); await p.tap('#playbtn'); ok('stops',await p.inner_text('#playbtn')=='▶')
    ok('no errors',not e,e); await c.close()
async def touch(b):
    e=[];c=await newctx(b,667);p=await page(c,e); await p.goto(U); await ready(p); await slide(p,20); await p.wait_for_timeout(600)
    g=await p.evaluate(GEO); ok('short phone: blanks on screen',g['low']<=0 or g['rows']>2,json.dumps(g)); await p.screenshot(path=f'{O}/short.png')
    cdp=await c.new_cdp_session(p)
    async def t(k,pts): await cdp.send('Input.dispatchTouchEvent',{'type':k,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
    await t('touchStart',[(150,200)]); await t('touchStart',[(150,200),(250,200)])
    for d in range(5,45,5): await t('touchMove',[(150-d,200),(250+d,200)])
    await p.wait_for_timeout(150); m=await p.evaluate(GEO); await t('touchEnd',[]); await p.wait_for_timeout(400); z=await p.evaluate(GEO)
    ok('pinch enlarges',z['h']>g['h']*1.5 and z['inc'],f"{g['h']} during {m['h']} after {z['h']}"); ok('pinch preview matches result',abs(m['w']-z['w'])<z['w']*.02)
    ok('zoom kept',float(await p.evaluate("localStorage.getItem('zoom:chorale')"))>1.5); await p.screenshot(path=f'{O}/pinched.png')
    await p.evaluate("localStorage.removeItem('zoom:chorale')"); await p.reload(); await ready(p)
    r=await p.evaluate("(()=>{const b=document.querySelectorAll('.blank .what')[3].getBoundingClientRect();return [b.left+b.width/2,b.top+12]})()")
    await t('touchStart',[tuple(r)]); await p.wait_for_timeout(500); h=await p.locator('.blank.droning').count(); await t('touchEnd',[]); await p.wait_for_timeout(200)
    ok('holding a blank sounds it',h==1 and await p.locator('.blank.droning').count()==0)
    await p.tap('#dronebtn'); await p.wait_for_timeout(100); ok('hold button lets go',await p.locator('.droning').count()==0)
    await pick(p,'s:bwv1007-1'); await p.wait_for_selector('#staff svg g.note'); await p.wait_for_timeout(1500)
    n=await p.locator('#staff svg g.note').count(); ok('solo opens',n>500 and await p.locator('#palette').count()==0,n)
    await p.locator('#staff svg g.note').nth(20).locator('.notehead').tap(force=True); await p.wait_for_timeout(700); ok('tap plays from a note',await p.locator('g.playing').count()>0); await p.screenshot(path=f'{O}/solo.png')
    await slide(p,90); await p.wait_for_timeout(700); ok('still plays after respacing',await p.locator('g.playing').count()>0); await p.tap('#playbtn')
    await pick(p,'1'); await p.wait_for_timeout(1200); g=await p.evaluate(GEO); ok('back to a chorale',g['n']==60 and g['cur']==g['sel'],json.dumps(g))
    ok('no errors',not e,e); await c.close()
async def drawer(b):
    e=[];c=await newctx(b);p=await page(c,e)
    cdp=await c.new_cdp_session(p); await cdp.send('Emulation.setSafeAreaInsetsOverride',{'insets':{'top':0,'bottom':34,'left':0,'right':0}})
    await p.goto(U)
    await p.evaluate('''async()=>{const l=await(await fetch('chorales/index.json')).json(),put=(n,done,miss)=>{const e=l.find(x=>x.riem==n).events,k=Math.round(e*done);
        localStorage.setItem('prog:'+n,JSON.stringify({r:Object.fromEntries([...Array(k).keys()].map(i=>[i,i%miss!=1])),a:{}}))};
        put(1,1,9);put(2,1,99);put(3,.4,5);put(5,.8,4);put(6,1,6);put(8,.1,99);localStorage.setItem('riem','4');localStorage.setItem('lastsel','4')}''')
    await p.reload(); await ready(p)
    low=await p.evaluate("innerHeight-Math.max(...[...document.querySelectorAll('#palette button')].map(b=>b.getBoundingClientRect().bottom))")
    ok('palette clears the home bar and round corners',34<=low<=60,low); await p.screenshot(path=f'{O}/home.png')
    ok('drawer starts empty and shut',await p.locator('.piece').count()==0 and await p.evaluate("document.querySelector('#contents').inert"))
    await p.tap('#pick'); await p.wait_for_timeout(500); await p.screenshot(path=f'{O}/drawer.png')
    ok('drawer lists all',await p.locator('.piece').count()==371,await p.inner_text('#sought p'))
    ok('open piece is marked and in view',await p.evaluate("(()=>{const r=document.querySelector('.piece.here').getBoundingClientRect();return r.top>60&&r.bottom<innerHeight})()") and (await p.inner_text('.piece.here .no'))=='4')
    ok('scores',[await p.locator(f'.piece[data-piece="{n}"] .score').inner_text() for n in (1,2,3)]==['✓ 53/60','✓ 56/57','18/46'],[await p.locator(f'.piece[data-piece="{n}"] .score').inner_text() for n in (1,2,3)])
    await p.fill('#sought input','uber'); await p.wait_for_timeout(250); ok('search ignores accents',await p.locator('.piece').count()>0,await p.locator('.piece').all_inner_texts()); await p.screenshot(path=f'{O}/search.png')
    await p.fill('#sought input','zzz'); await p.wait_for_timeout(200); ok('says when nothing fits',await p.locator('.none').count()==1)
    await p.get_by_role('tab',name='Violin').tap(); await p.wait_for_timeout(300); await p.screenshot(path=f'{O}/violin.png')
    ids=await p.evaluate("[...document.querySelectorAll('.piece')].map(x=>x.dataset.piece)"); ok('all the violin movements',len(ids)==32,len(ids)); await p.get_by_role('tab',name='Cello').tap(); await p.wait_for_timeout(200); ids+=await p.evaluate("[...document.querySelectorAll('.piece')].map(x=>x.dataset.piece)"); ok('all the cello movements',len(ids)==74,len(ids)-32)
    await p.touchscreen.tap(380,400); await p.wait_for_timeout(500); ok('a tap beside it shuts it',not await p.evaluate("document.querySelector('#contents').classList.contains('open')"))
    await p.tap('#pick'); await p.wait_for_timeout(300); await p.keyboard.press('Escape'); await p.wait_for_timeout(300); ok('Escape shuts it',await p.evaluate("document.querySelector('#contents').inert"))
    for i in ids:
        await pick(p,i)
        await p.wait_for_function("i=>{const t=document.querySelector('#pick').innerText;return t.startsWith('BWV '+i.slice(5,9))&&document.querySelectorAll('#staff g.note').length>0}",arg=i,timeout=20000)
        if i in('s:bwv1004-5','s:bwv1006-1','s:bwv1001-1','s:bwv1003-3','s:bwv1008-4','s:bwv1010-4','s:bwv1011-2','s:bwv1012-2'): await p.wait_for_timeout(400); await p.screenshot(path=f'{O}/{i[2:]}.png')
    ok('every solo movement opens',await p.locator('#loadmsg').count()==0)
    await pick(p,'s:bwv1001-1'); await p.wait_for_timeout(1200); await p.tap('#playbtn'); await p.wait_for_timeout(900); ok('plays',await p.locator('g.playing').count()>0); await p.tap('#playbtn')
    ok('no errors',not e,e); await c.close()
async def offline(b):
    e=[];c=await newctx(b,sw='allow');p=await page(c,e); await p.goto(U); await ready(p)
    await p.evaluate('navigator.serviceWorker.ready'); await p.wait_for_timeout(1500); await p.reload(); await ready(p); await pick(p,'7'); await p.wait_for_timeout(1200)
    await c.set_offline(True); await p.reload(); await ready(p); ok('opens offline at the last chorale',(await p.inner_text('#pick')).startswith('7 ·') and await p.locator('.blank').count()==89)
    await pick(p,'9'); await p.wait_for_timeout(500); ok('says when a new one needs a connection','offline' in await p.text_content('#loadmsg')); await c.close()
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--autoplay-policy=no-user-gesture-required','--mute-audio'])
        r=await asyncio.gather(spacing(b),game(b),touch(b),drawer(b),offline(b),return_exceptions=True)
        for x in r:
            if x: ok('ran to the end',False,str(x)[:600])
        await b.close()
    print(f'{bad} failed' if bad else 'all passed')
asyncio.run(main())
sys.exit(1 if bad else 0)
