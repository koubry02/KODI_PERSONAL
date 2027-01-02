import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
def tap(pg,sel):
    b=pg.locator(sel).first.bounding_box(); pg.touchscreen.tap(b['x']+b['width']/2,b['y']+b['height']/2)
act=lambda pg:pg.evaluate("document.activeElement?.getAttribute('aria-label')")
KB=340
with sync_playwright() as p:
  for w,hh in ((440,956),(375,667)):
    b,c,pg=phone(p); pg.set_viewport_size({'width':w,'height':hh}); pg.goto('http://localhost:8787/'); link(pg); pg.wait_for_timeout(1500)
    top=lambda s:pg.locator(s).first.bounding_box()
    def seen(n,s): r=top(s); ok(n+': clear of the keyboard',r['y']>40 and r['y']+r['height']<hh-KB,(round(r['y']),hh-KB))
    if pg.locator('.sheet:has(input)').count():
        pg.wait_for_timeout(500); seen('first name','.sheet input'); seen('its button','.sheet .big'); ok('no cursor before the finger',act(pg)!='Your name')
        pg.screenshot(path='/tmp/lune_shots/n%d.png'%w); tap(pg,'.sheet input'); pg.wait_for_timeout(200); ok('tap',act(pg)=='Your name'); pg.keyboard.type('Sara'); ok('typed',pg.input_value('.sheet input')=='Sara'); tap(pg,'.sheet .big'); pg.wait_for_timeout(1700)
    if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(600)
    tap(pg,'#home .gear'); pg.wait_for_timeout(600); tap(pg,'.sheet .line-item'); pg.wait_for_timeout(700); pg.screenshot(path='/tmp/lune_shots/s%d.png'%w)
    seen('settings name','.sheet input'); tap(pg,'.sheet input'); pg.wait_for_timeout(200); ok('tap',act(pg)=='Your name'); a=top('.sheet input')
    pg.keyboard.press('End'); pg.keyboard.type('h'); ok('typed',pg.input_value('.sheet input')=='Sarah',pg.input_value('.sheet input')); ok('it stands still',top('.sheet input')==a and pg.evaluate("document.querySelector('.sheet input').style.cssText")=='')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(700); ok('closed',pg.locator('.sheet').count()==0)
    tap(pg,'#home .gear'); pg.wait_for_timeout(600); ok('saved','Sarah' in pg.locator('.sheet').text_content()); pg.touchscreen.tap(w/2,60); pg.wait_for_timeout(600)
    tap(pg,'#to-find'); pg.wait_for_timeout(500); pg.screenshot(path='/tmp/lune_shots/f%d.png'%w); seen('search','#q'); a=top('#q'); tap(pg,'#q'); pg.wait_for_timeout(200); ok('tap',act(pg)=='Search movies and series',act(pg)); pg.keyboard.type('salt',delay=40); pg.wait_for_timeout(700)
    ok('typed',pg.input_value('#q')=='salt'); ok('results',pg.locator('.hit').count()>0); ok('it stands still',top('#q')==a); pg.screenshot(path='/tmp/lune_shots/g%d.png'%w)
    tap(pg,'.find button'); pg.wait_for_timeout(200); ok('clear keeps the cursor',pg.input_value('#q')=='' and act(pg)=='Search movies and series',act(pg)); pg.keyboard.type('tide'); ok('and types on',pg.input_value('#q')=='tide'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500); ok('closed by the key',act(pg)is None)
    tap(pg,'.find svg'); pg.wait_for_timeout(200); ok('a tap on the glass',act(pg)=='Search movies and series')
    pg.evaluate("document.activeElement.blur(); lune.look('')") if False else pg.evaluate("document.activeElement.blur()"); tap(pg,'.find button'); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#find .scroll').scrollTo(0,300)"); pg.wait_for_timeout(300); r=top('#q'); ok('scrolled: it stays in reach',0<r['y']<200,r['y']); pg.screenshot(path='/tmp/lune_shots/h%d.png'%w)
    tap(pg,'#to-remote'); pg.wait_for_timeout(600); open('/tmp/faketv/keyboard','w').close(); pg.wait_for_selector('.sheet:has(input)',timeout=8000); pg.wait_for_timeout(400); seen('text for the TV','.sheet input'); tap(pg,'.sheet input'); pg.keyboard.type('night'); pg.wait_for_timeout(400); ok('typed',pg.input_value('.sheet input')=='night'); pg.screenshot(path='/tmp/lune_shots/t%d.png'%w); os.remove('/tmp/faketv/keyboard'); pg.wait_for_timeout(2500); ok('gone with the TV\'s',pg.locator('.sheet:has(input)').count()==0)
    print([e for e in pg.errs if '404' not in e][:4]); b.close()
