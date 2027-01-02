import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
def tap(pg,sel):
    b=pg.locator(sel).first.bounding_box(); pg.touchscreen.tap(b['x']+b['width']/2,b['y']+b['height']/2)
with sync_playwright() as p:
    b,c,pg=phone(p); pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(800)
    ok('an iPhone to the app',pg.evaluate('/iPhone/.test(navigator.userAgent)'))
    s=pg.locator('.sheet .big'); 
    if s.count(): print('sheet:',pg.locator('.sheet h2').first.text_content()); pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(600)
    tap(pg,'#to-find'); pg.wait_for_timeout(500); tap(pg,'#q'); pg.wait_for_timeout(400)
    ok('a tap on the box types',pg.evaluate("document.activeElement.id")=='q'); ok('it is back in its place',pg.evaluate("document.querySelector('#q').style.transform")=='')
    pg.keyboard.type('salt'); pg.wait_for_timeout(500); ok('text',pg.input_value('#q')=='salt'); ok('results',pg.locator('.hit').count()>0)
    pg.evaluate("document.activeElement.blur()"); pg.wait_for_timeout(500); ok('no room left behind',pg.evaluate("getComputedStyle(document.querySelector('#app')).getPropertyValue('--kb')").strip()=='0px')
    tap(pg,'.find label svg'); pg.wait_for_timeout(300); ok('a tap beside it too',pg.evaluate("document.activeElement.id")=='q')
    tap(pg,'.find button'); pg.wait_for_timeout(300); ok('clear',pg.input_value('#q')=='')
    pg.evaluate("document.activeElement.blur()"); tap(pg,'#to-home'); pg.wait_for_timeout(500); tap(pg,'#home .gear'); pg.wait_for_timeout(700); tap(pg,'.sheet .line-item'); pg.wait_for_timeout(700)
    ok('name: the box has the cursor at once',pg.evaluate("document.activeElement.getAttribute('aria-label')")=='Your name'); pg.keyboard.type('x'); pg.keyboard.press('Enter'); pg.wait_for_timeout(700); ok('sheet gone',pg.locator('.sheet').count()==0)
    # the pill
    c.set_offline(True); pg.wait_for_timeout(700); tap(pg,'#to-remote'); pg.wait_for_timeout(500); pg.locator('#remote .switch button').nth(1).click(); n=set()
    for _ in range(8):
        tap(pg,'.wheel [data-k=down]'); pg.wait_for_timeout(120); n.add(pg.locator('.say').count()); y=pg.evaluate("document.querySelector('.say')?.getBoundingClientRect().top")
    ok('one pill that stays',n=={1} and y>0,(n,y)); pg.screenshot(path='/tmp/lune_shots/pill.png')
    print(pg.errs[:4]); b.close()
