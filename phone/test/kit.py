"""A phone in Chrome, linked to the paper TV (faketv.py): what the cases, tour.py and press.py share."""
import sys, time, json, re, os
from playwright.sync_api import sync_playwright
def tv(c): open('/tmp/faketv/in','w').write(c+'\n')
def did(): return json.load(open('/tmp/faketv/did.json'))
def art(name):
    n=int(re.sub(r'\D','',name) or 0); wide=name.startswith('w')
    c=[('#0d2a4d','#2f78b8','#d6ecff','#25629b','#1c476f','#0e2740'),('#1c2a4a','#c4684a','#f4d5a0','#96604f','#684a48','#141a28'),('#2b2e36','#7b7f8a','#eceef2','#5b5f69','#41444d','#15161a'),('#24401f','#8a9a4a','#fbf3c8','#66772f','#46552a','#12180c'),('#1a1040','#5b3aa0','#d9c8ff','#4a2f86','#332066','#120a28'),('#3a1018','#a5392a','#f7c46a','#8a2d24','#5c1f1c','#1c0a0c')][n%6]
    x=40+n*13%40
    vb='0 0 160 90' if wide else '0 0 120 180'
    k=1 if wide else 1.7
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{640 if wide else 342}" height="{360 if wide else 513}" preserveAspectRatio="xMidYMax slice"><linearGradient id="a" x2="0" y2="1"><stop stop-color="{c[0]}"/><stop offset="1" stop-color="{c[1]}"/></linearGradient><rect width="200" height="200" fill="url(#a)"/><g transform="scale({k})"><circle cx="{x}" cy="34" r="14" fill="{c[2]}"/><path d="M0 56Q25 32 50 54T100 50T160 48V200H0Z" fill="{c[3]}"/><path d="M0 68Q16 50 32 68T64 66T96 68T128 66T160 66V200H0Z" fill="{c[4]}"/><path d="M0 82Q8 70 16 82T32 82T48 81T64 82T80 81T96 82T112 81T128 82T144 81T160 82V200H0Z" fill="{c[5]}"/></g></svg>'
NAMES=['Slow Thunder','Low Tide','Glass Coast','A House of Wind','Ember Valley','North by Night','Salt Road','The Quiet Engine','Paper Suns','Night Ferry','Harbour Nine','The Far Orchard']
def cine(route):
    from urllib.parse import unquote
    u=route.request.url
    h={'access-control-allow-origin':'*'}
    m=re.search(r'/catalog/(\w+)/top/search=(.*)\.json',u)
    if m:
        q=unquote(m[2]).lower(); b=100 if m[1]=='series' else 200
        return route.fulfill(json={'metas':[{'id':'tt%07d'%(b+i),'imdb_id':'tt%07d'%(b+i),'name':n,'releaseInfo':'202%d'%(i%7),'poster':'https://img.test/p%d.jpg'%i} for i,n in enumerate(NAMES) if q in n.lower() and (i%2==(b==200) or i>9)]},headers=h)
    m=re.search(r'/meta/(\w+)/tt0*(\d+)\.json',u)
    if m:
        i=int(m[2])%100; ser=m[1]=='series'
        v=[{'season':s,'episode':e,'name':['Homecoming','The Long Way Round','Salt','What the River Said','A Door Left Open'][(e+s)%5],'released':'2026-%02d-%02dT00:00:00Z'%(9+s, e*4) if s<3 else '2027-01-%02dT00:00:00Z'%(e*3),'thumbnail':'https://img.test/w%d.jpg'%(e+s)} for s in (1,2,3) for e in range(1,7)]
        return route.fulfill(json={'meta':{'name':NAMES[i%12],'imdb_id':'tt%07d'%int(m[2]),'moviedb_id':int(m[2]),'releaseInfo':'2026','imdbRating':'8.%d'%(i%10),'runtime':'1h 52min','genres':['Drama','Mystery'],'description':'A mapmaker comes home to a town the sea is slowly taking back, and finds her own handwriting on every map. The harbour keeps its lights on for ships nobody has seen in years, and every tide brings back a street.','poster':'https://img.test/p%d.jpg'%i,'background':'https://img.test/w%d.jpg'%i,'released':'2026-01-01T00:00:00Z','trailers':[{'source':'abcdefghijk'}],**({'videos':v} if ser else {})}},headers=h)
    return route.fulfill(json={'metas':[]},headers=h)
def phone(p, ua=None, store=None):
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']+(['--use-file-for-fake-video-capture='+store] if store else []))
    d=dict(p.devices['iPhone 15 Pro']); d.pop('default_browser_type',None); d['viewport']={'width':402,'height':874}; d.pop('screen',None)
    if ua: d['user_agent']=ua
    c=b.new_context(**d)
    c.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>%s});" % ('true' if not ua else 'false'))
    c.add_init_script("addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent=':root{--top:59px!important;--bottom:34px!important}';document.head.append(s)})")
    c.route('https://img.test/**',lambda r:r.fulfill(body=art(r.request.url.split('/')[-1]),content_type='image/svg+xml',headers={'access-control-allow-origin':'*'}))
    c.route('https://v3-cinemeta.strem.io/**',cine)
    pg=c.new_page(); pg.errs=[]
    pg.on('pageerror',lambda e:pg.errs.append(str(e))); pg.on('console',lambda m: m.type in('error','warning') and pg.errs.append(m.text))
    return b,c,pg
def link(pg,wait='.sheet.in'):
    if os.path.exists('/tmp/faketv/link.txt'): os.remove('/tmp/faketv/link.txt')
    tv('pair')
    while not os.path.exists('/tmp/faketv/link.txt'): time.sleep(.1)
    time.sleep(.3)
    pg.goto(open('/tmp/faketv/link.txt').read())
    pg.wait_for_selector(wait,timeout=15000); pg.wait_for_timeout(700)
def named(pg,name='Yassine'):
    pg.fill('.sheet input',name); pg.click('.sheet .big'); pg.wait_for_timeout(1200)
    later(pg)
def later(pg):
    """Lune asks about notifications once; not now."""
    b=pg.get_by_text('Not now',exact=True)
    if b.count(): b.first.click(); pg.wait_for_timeout(500)
def sheet(files,out,w=402):
    from PIL import Image
    ims=[Image.open(f).convert('RGB') for f in files]; h=int(w*ims[0].height/ims[0].width)
    o=Image.new('RGB',((w+12)*len(ims),h),'#555')
    for i,m in enumerate(ims): o.paste(m.resize((w,h)),(i*(w+12),0))
    o.save(out)
