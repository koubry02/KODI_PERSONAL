import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g:print('ok  ' if g else 'WRONG',n)
with sync_playwright() as p:
    b,c,pg=phone(p); f=[]
    def shot(n): pg.screenshot(path=f'/tmp/lune_shots/s_{n}.png'); f.append(f'/tmp/lune_shots/s_{n}.png')
    pg.goto('http://localhost:8787/'); link(pg); named(pg)
    # title page mid-way, then there
    pg.locator('#home .row').nth(1).locator('button').first.click(); pg.wait_for_timeout(140); shot('grow'); pg.wait_for_timeout(900); shot('title')
    pg.locator('.page .scroll').evaluate('e=>e.scrollTop=420'); pg.wait_for_timeout(300); shot('eps')
    # edge swipe back with real touches
    cd=c.new_cdp_session(pg)
    def touch(t,x,y): cd.send('Input.dispatchTouchEvent',{'type':t,'touchPoints':[] if t=='touchEnd' else [{'x':x,'y':y}]})
    touch('touchStart',8,500)
    for x in range(20,220,20): touch('touchMove',x,500); pg.wait_for_timeout(12)
    shot('swipe')
    for x in range(220,360,30): touch('touchMove',x,500); pg.wait_for_timeout(12)
    touch('touchEnd',0,0); pg.wait_for_timeout(500); ok('swiped away',pg.locator('.page').count()==0)
    # heart in the list
    pg.click('#to-find'); pg.fill('#q','coast'); pg.wait_for_timeout(700); pg.locator('.hit .heart').first.click(); pg.wait_for_timeout(1200)
    pg.click('#to-list'); pg.wait_for_timeout(600); shot('list')
    h=json.load(open('/tmp/faketv/hearts.json')); ok('heart on TV',list(h['on'])==['show:102'])
    pg.click('#to-remote'); pg.wait_for_timeout(700); shot('remote')
    t=time.time(); n=len(did()['did']); pg.click('#remote .control .full')
    while len(did()['did'])==n: time.sleep(.01)
    print('pause reached the TV after %d ms'%((time.time()-t)*1000),did()['did'][-1])
    pg.wait_for_timeout(300); pg.get_by_role('button',name='Subtitles').first.click(); pg.wait_for_timeout(700); shot('subs')
    pg.locator('.sheet .line-item').nth(2).click(); pg.wait_for_timeout(600); ok('subtitle',any('SetSubtitle' in x and '"subtitle": 1' in x for x in did()['did']))
    pg.locator('#remote .switch button').nth(1).click(); pg.wait_for_timeout(500); shot('arrows')
    pg.locator('[data-k=up]').click(); pg.wait_for_timeout(300); print(did()['did'][-3:])
    pg.click('#to-home'); pg.wait_for_timeout(300); pg.locator('#home .row').nth(1).locator('button').first.click(); pg.wait_for_timeout(700)
    pg.locator('.page .big').click(); pg.wait_for_timeout(600); shot('replace')
    pg.locator('.sheet .big').first.click(); pg.wait_for_timeout(1500); print(did()['did'][-3:])
    print(pg.errs); sheet(f[:5],'/tmp/lune_shots/a.png'); sheet(f[5:],'/tmp/lune_shots/b.png'); b.close()
