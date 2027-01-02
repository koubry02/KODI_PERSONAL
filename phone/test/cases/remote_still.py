import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
with sync_playwright() as p:
    for w,hh in ((402,874),(440,956),(375,667),(412,915)):
        b,c,pg=phone(p); pg.set_viewport_size({'width':w,'height':hh}); pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(700)
        if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(500)
        ys=set()
        pg.locator('#to-remote').click()
        for _ in range(30): ys.add(round(pg.evaluate("document.querySelector('.control').getBoundingClientRect().top+document.querySelector('#remote .scroll').scrollTop"))); pg.wait_for_timeout(60)
        print(w,hh,'faces',pg.locator('#remote .who').count(),'the buttons were at',ys); pg.screenshot(path='/tmp/lune_shots/st%d.png'%w); b.close()
