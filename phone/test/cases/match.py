import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
from PIL import Image
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
def swipe(pg,dx,dy,hold=False,steps=8):
    try:
        b=pg.locator('.card:not(.ghost)[style*="--at: 0"]').last.bounding_box(timeout=6000)
    except Exception:
        if pg.locator('.last,.one_').count(): return
        pg.screenshot(path='/tmp/lune_shots/stuck.png'); print('STUCK',pg.evaluate("document.querySelector('.stack').innerHTML.slice(0,900)"),pg.errs); raise
    if not b: pg.wait_for_timeout(300); return swipe(pg,dx,dy,hold,steps)     # the card was just leaving
    x,y=b['x']+b['width']/2,b['y']+b['height']/2
    pg.mouse.move(x,y); pg.mouse.down()
    for i in range(1,steps+1): pg.mouse.move(x+dx*i/steps,y+dy*i/steps); pg.wait_for_timeout(12)
    if not hold: pg.mouse.up(); pg.wait_for_timeout(420)
S=[]
def s(pg,n): pg.screenshot(path=f'/tmp/lune_shots/m{n}.png'); S.append(f'/tmp/lune_shots/m{n}.png')
with sync_playwright() as p:
    b,c,pg=phone(p); pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(600)
    if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(500)
    b2,c2,p2=phone(p); p2.goto('http://localhost:8787/'); link(p2); named(p2,'Sara'); p2.wait_for_timeout(600)
    if p2.locator('.sheet .big').count(): p2.locator('.sheet .big').last.click(); p2.wait_for_timeout(500)
    pg.click('#to-list'); pg.wait_for_timeout(700); s(pg,0)
    t=time.time(); pg.get_by_role('button',name='Match',exact=True).click(); pg.wait_for_selector('.card:not(.ghost)',timeout=20000); print('first card after %.1f s'%(time.time()-t)); pg.wait_for_timeout(900); s(pg,1)
    swipe(pg,80,10,True); s(pg,2); pg.mouse.up(); pg.wait_for_timeout(400)
    b0=pg.locator('.card[style*="--at: 0"] .words h2').last.text_content(); pg.mouse.click(200,420); pg.wait_for_timeout(500); s(pg,3); pg.mouse.click(200,420); pg.wait_for_timeout(400)
    swipe(pg,70,-120,True); s(pg,4); pg.mouse.up(); pg.wait_for_timeout(900)
    ok('the next one is there',pg.locator('.card[style*="--at: 0"] .words h2').last.text_content()!=b0)
    was=pg.locator('.card[style*="--at: 0"] .words h2').last.text_content(); swipe(pg,-160,0); pg.click('.votes .small >> nth=0'); pg.wait_for_timeout(600); ok('taken back',pg.locator('.card[style*="--at: 0"] .words h2').last.text_content()==was,was)
    n=0; t=time.time()
    while not pg.locator('.last').count() and n<40: swipe(pg,170 if n%3==0 else -170,0,steps=5); n+=1
    print('alone: the three after',n,'swipes'); pg.wait_for_timeout(700); s(pg,5)
    pg.get_by_role('button',name='Try again').click(); pg.wait_for_selector('.card:not(.ghost)',timeout=20000); pg.wait_for_timeout(500); n=0
    while not pg.locator('.last').count() and n<40: swipe(pg,-170,0,steps=5); n+=1
    print('again: after',n); pg.wait_for_timeout(600); pg.locator('.last button').nth(1).click(); pg.wait_for_selector('.one_'); pg.wait_for_timeout(700); s(pg,6)
    pg.locator('.votes .big').first.click(); pg.wait_for_timeout(500); 
    if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').first.click(); pg.wait_for_timeout(400)
    print('played:',[d for d in did()['did'] if 'play' in str(d).lower()][-1:]); 
    if not pg.locator('.with').count(): print('NO people button')
    pg.locator('.with').click(); pg.wait_for_timeout(500); s(pg,7); pg.locator('.sheet .big').first.click(); pg.wait_for_timeout(900)
    p2.wait_for_selector('.sheet.in',timeout=6000); p2.wait_for_timeout(500); s(p2,8); p2.locator('.sheet .big').first.click(); p2.wait_for_selector('.card:not(.ghost)',timeout=20000); pg.wait_for_timeout(900)
    p2.locator('.match .switch button').nth(1).click(); p2.wait_for_timeout(500); pg.wait_for_timeout(300); s(pg,9); p2.wait_for_timeout(600); ok('his switch stayed',pg.locator('.match .switch button').nth(0).get_attribute('aria-pressed')=='true' and p2.locator('.match .switch button').nth(1).get_attribute('aria-pressed')=='true')
    n=0
    while n<30 and not (pg.locator('.last,.one_').count()):
        swipe(pg,-170,0,steps=4)
        if pg.locator('.last,.one_').count() or p2.locator('.last,.one_').count(): break
        swipe(p2,-170,0,steps=4); n+=1
    pg.wait_for_timeout(700); print('together after',n,'each:', 'three' if pg.locator('.last').count() else 'both yes')
    if pg.locator('.last').count():
        ok('the same three',[x.text_content() for x in pg.locator('.last strong').all()]==[x.text_content() for x in p2.locator('.last strong').all()])
        pg.locator('.last button').nth(0).click(); pg.wait_for_timeout(600); s(pg,10); p2.locator('.last button').nth(2).click()
    p2.wait_for_selector('.one_'); pg.wait_for_selector('.one_'); pg.wait_for_timeout(700); s(pg,11)
    ok('the same end',pg.locator('.one_ h1').text_content()==p2.locator('.one_ h1').text_content(),pg.locator('.one_ h1').text_content())
    p2.locator('.match .back').click(); pg.wait_for_timeout(900); pg.locator('.match .back').click(); pg.wait_for_timeout(4500)
    ok('on the Watchlist',pg.locator('#list .poster').count()>3,pg.locator('#list .poster').count()); print(pg.errs[:4],p2.errs[:4]); b.close(); b2.close()
I=[Image.open(x).convert('RGB') for x in S]; w,h=I[0].size; H=int(h*320/w)
o=Image.new('RGB',(6*325,2*(H+5)),(60,60,60))
for n,i in enumerate(I[:12]): o.paste(i.resize((320,H)),((n%6)*325,(n//6)*(H+5)))
o.save('/tmp/ab.png')
