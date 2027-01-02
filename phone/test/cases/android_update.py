import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
AND='Mozilla/5.0 (Linux; Android 16; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36'
with sync_playwright() as p:
    b,c,pg=phone(p,AND)
    c.add_init_script("window.did=[];window.LuneAndroid={ready(){},update(){did.push('update')},check(){setTimeout(()=>lune.checked('1.99'),300)},tick(){},playing(){},unlinked(){},model(){return 'Galaxy'}}")
    pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(600)
    if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(500)
    ok('quiet when there is none',pg.locator('.fresh').count()==0)
    pg.evaluate("lune.newer('1.99')"); pg.wait_for_timeout(700); ok('it asks',pg.locator('.sheet h2').text_content()=='Lune 1.99 is ready')
    pg.get_by_text('Later').click(); pg.wait_for_timeout(600); ok('and stays on For You after Later',pg.locator('.fresh').count()==1 and pg.locator('.gear.dot').count()==1); pg.screenshot(path='/tmp/lune_shots/u1.png')
    pg.evaluate("lune.newer('1.99')"); pg.wait_for_timeout(500); ok('it does not ask twice',pg.locator('.sheet').count()==0)
    pg.reload(); pg.wait_for_timeout(1500); ok('still there after a restart',pg.locator('.fresh').count()==1)
    pg.click('.fresh'); pg.wait_for_timeout(300); ok('one tap updates',pg.evaluate('did')==['update'])
    print(pg.errs[:3]); b.close()
from PIL import Image
Image.open('/tmp/lune_shots/u1.png').convert('RGB').resize((402,874)).save('/tmp/ab.png')
