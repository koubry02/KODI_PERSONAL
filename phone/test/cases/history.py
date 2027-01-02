import json,os,time
from playwright.sync_api import sync_playwright
T='/tmp/faketv'
def cmd(c): open(T+'/in','w').write(c+'\n')
def hist():
    try: return [(m['key'],m['s'],m['e'],m['on']) for m in json.load(open(T+'/history.json'))]
    except Exception: return []
bad=0
def ck(w,g,want=True):
    global bad; ok=g==want; bad+=not ok; print('ok   ' if ok else 'WRONG',w,'' if ok else '%r instead of %r'%(g,want))
with sync_playwright() as p:
    d=dict(p.devices['iPhone 15 Pro']); d.pop('default_browser_type',None); d.pop('screen',None); d['viewport']={'width':440,'height':956}
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); c=b.new_context(**d); c.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})"); pg=c.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    os.path.exists(T+'/link.txt') and os.remove(T+'/link.txt'); cmd('pair')
    for _ in range(80):
        if os.path.exists(T+'/link.txt'): break
        time.sleep(.1)
    time.sleep(.5); pg.goto(open(T+'/link.txt').read()); pg.wait_for_selector('.sheet.in',timeout=20000); pg.fill('.sheet input','Sara'); pg.click('.sheet .big'); time.sleep(2)
    pg.click('#to-home') if pg.locator('#to-home').count() else None; time.sleep(.8)
    names=lambda: pg.evaluate("[...document.querySelectorAll('#home .part')].filter(s=>s.querySelector('h2').textContent==='Recently Watched').flatMap(s=>[...s.querySelectorAll('.wide')].map(w=>w.innerText.replace(/\\n/g,' | ')))")
    print(names()); ck('the row is there',len(names()),3)
    pg.evaluate("[...document.querySelectorAll('#home .part')].find(s=>s.querySelector('h2').textContent==='Recently Watched').scrollIntoView({block:'center'})"); time.sleep(.6); pg.screenshot(path='/tmp/h1.png')
    # a series
    pg.locator('#home .part',has_text='Watchlist').first.locator('.poster').first.click(); pg.wait_for_selector('.epline',timeout=9000); time.sleep(1.5)
    press=lambda: pg.evaluate("[...document.querySelectorAll('.seen')].map(b=>b.dataset.s+'x'+b.dataset.e+':'+b.getAttribute('aria-pressed'))")
    print(press(), pg.locator('.page .big').inner_text()); pg.evaluate("document.querySelector('.epline').scrollIntoView({block:'start'})"); time.sleep(.4)
    before=press(); t=pg.locator('.seen[aria-pressed=false]').first; at=t.get_attribute('data-s')+'x'+t.get_attribute('data-e'); t.click(); time.sleep(1.2)
    ck('ticked',at+':true' in press()); print(hist()); ck('the TV has it',bool(hist()) and hist()[-1][3]); pg.screenshot(path='/tmp/h2.png')
    pg.locator('.seen[data-s="%s"][data-e="%s"]'%tuple(at.split('x'))).click(); time.sleep(1.2); ck('and off again',hist()[-1][3],False); ck('unticked',at+':false' in press())
    pg.click('.page .back'); time.sleep(.7)
    # a film, with the TV off
    cmd('drop'); 
    pg.evaluate("[...document.querySelectorAll('#home .part')].find(s=>s.querySelector('h2').textContent==='Trending movies').scrollIntoView({block:'center'})"); time.sleep(.6)
    pg.locator('#home .part',has_text='Trending movies').locator('.poster').nth(2).click(); time.sleep(2.2); w=pg.locator('.page .more .plain:not(.off)').all_inner_texts(); print(w); pg.screenshot(path='/tmp/h3.png')
    ck('a film can be marked','Mark as watched' in w); pg.click('text=Mark as watched'); time.sleep(1.5); ck('it says so','Watched' in pg.locator('.page .more .plain:not(.off)').all_inner_texts()); pg.screenshot(path='/tmp/h4.png')
    pg.click('.page .back'); time.sleep(5); print(names(), hist()[-1]); ck('first in the row',len(names()),4); ck('the TV got it',hist()[-1][0].startswith('movie:') and hist()[-1][3])
    pg.locator('#home .part',has_text='Recently Watched').locator('.wide').first.click(button='left',delay=700); time.sleep(.8); print(pg.locator('.sheet.in').inner_text().replace('\n',' | ')); pg.screenshot(path='/tmp/h5.png')
    print('errors',errs,'bad',bad)
