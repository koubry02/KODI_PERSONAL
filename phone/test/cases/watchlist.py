import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g:print('ok  ' if g else 'WRONG',n)
def hearts(): return json.load(open('/tmp/faketv/hearts.json'))
with sync_playwright() as p:
    b,c,pg=phone(p); f=[]
    def shot(n): pg.screenshot(path=f'/tmp/lune_shots/s_{n}.png'); f.append(f'/tmp/lune_shots/s_{n}.png')
    pg.goto('http://localhost:8787/'); link(pg); named(pg)
    # offline: opens? saves? sends later
    pg.click('#to-find'); pg.fill('#q','river'); pg.wait_for_timeout(400); shot('none')
    pg.fill('#q','salt'); pg.wait_for_timeout(700)
    c.set_offline(True); pg.wait_for_timeout(500); ok('offline shown',pg.locator('.pill').text_content()=='Offline')
    pg.locator('.hit .heart').first.click(); pg.wait_for_timeout(600); shot('offheart')
    pg.click('#to-list'); pg.wait_for_timeout(400); shot('waiting'); ok('waiting tag',pg.locator('.tag').count()==1)
    c.set_offline(False); pg.wait_for_timeout(2500); ok('back on',pg.locator('.pill').text_content()=='TV is on'); ok('heart arrived later','movie:206' in hearts()['on'])
    ok('tag gone',pg.locator('.tag').count()==0)
    # a list change on the TV reaches the phone
    tv('add'); pg.wait_for_timeout(4500); ok('new title from the TV',pg.locator('#list .poster').count()>=5)
    # nothing plays
    tv('nothing'); pg.wait_for_timeout(1500); pg.click('#to-remote'); pg.wait_for_timeout(500); pg.locator('#remote .switch button').first.click(); pg.wait_for_timeout(500); shot('nothing')
    pg.locator('#remote .switch button').nth(1).click()
    open('/tmp/faketv/keyboard','w').close(); pg.wait_for_timeout(1600); shot('type'); pg.fill('.sheet input','hello'); pg.wait_for_timeout(300); print(did()['did'][-1]); os.remove('/tmp/faketv/keyboard'); pg.wait_for_timeout(1200); ok('sheet gone',pg.locator('.sheet').count()==0)
    pg.click('#to-home'); pg.wait_for_timeout(300); pg.click('.pill'); pg.wait_for_timeout(700); shot('settings'); pg.mouse.click(200,100); pg.wait_for_timeout(500)
    # hold a poster
    x=pg.locator('#home .row').nth(0).locator('button').first.bounding_box(); pg.mouse.move(x['x']+50,x['y']+50); pg.mouse.down(); pg.wait_for_timeout(600); pg.mouse.up(); pg.wait_for_timeout(500); shot('hold'); ok('hold is not a tap',pg.locator('.page').count()==0)
    pg.mouse.click(200,60); pg.wait_for_timeout(500)
    tv('unlink'); 
    n=len(did()['phones'])
    for _ in range(n): tv('unlink'); time.sleep(.2)
    pg.wait_for_timeout(2500); shot('unlinked')
    print(pg.errs[:5]); sheet(f[:4],'/tmp/lune_shots/a.png'); sheet(f[4:],'/tmp/lune_shots/b.png'); b.close()
