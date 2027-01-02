import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
with sync_playwright() as p:
    b,c,pg=phone(p); c.grant_permissions(['clipboard-read','clipboard-write'],origin='http://localhost:8787'); pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(900)
    s=pg.locator('.sheet .big')
    if s.count(): pg.locator('.sheet .big').last.click(); pg.wait_for_timeout(600)
    title=lambda: pg.locator('.page h1').last.text_content() if pg.locator('.page').count() else None
    def back():
        while pg.locator('.page').count(): pg.locator('.page .back').last.click(); pg.wait_for_timeout(600)
    def share(t,want,q=None):
        pg.evaluate("t=>lune.look(t)",t); pg.wait_for_timeout(1600); got=title() or pg.input_value('#q'); ok(t[:60],got==want,got); back()
    share('https://www.imdb.com/title/tt0000106/?ref_=ext_shr','Salt Road')
    share('Low Tide (2025) - IMDb https://www.imdb.com/title/tt0000201/','Low Tide')
    share('Watch "Slow Thunder | Official Trailer 2" on YouTube https://youtu.be/abcdefghijk','Slow Thunder')
    share('https://trakt.tv/shows/slow-thunder','Slow Thunder')
    share('tide','tide'); pg.evaluate("lune.look('zzz qqq')"); pg.wait_for_timeout(900); ok('nothing found',pg.locator('.page').count()==0)
    pg.evaluate("lune.look('https://youtu.be/abcdefghijk')"); pg.wait_for_timeout(1500); print('only a link:',pg.locator('.say').all_text_contents()); pg.wait_for_timeout(3500)
    pg.evaluate("lune.look('https://example.com/a.b')"); pg.wait_for_timeout(700); print('unknown link:',pg.locator('.say').all_text_contents())
    ok('Paste is there',pg.locator('.paste').is_visible()); pg.screenshot(path='/tmp/lune_shots/sh1.png')
    pg.evaluate("navigator.clipboard.writeText('https://www.imdb.com/title/tt0000100/')"); pg.locator('.paste').click(); pg.wait_for_timeout(1500); ok('pasted',title()=='Slow Thunder',title()); pg.screenshot(path='/tmp/lune_shots/sh2.png'); back()
    pg.locator('#q').fill('https://www.imdb.com/title/tt0000100/'); pg.wait_for_timeout(1500); ok('a link typed or pasted in the box',title()=='Slow Thunder',title()); back()
    # from cold, as the Android app opens it
    pg.goto('http://localhost:8787/?q='+'https%3A%2F%2Fwww.imdb.com%2Ftitle%2Ftt0000106%2F'); pg.wait_for_timeout(2500); ok('from cold',title()=='Salt Road',title()); back()
    pg.goto('http://localhost:8787/?title=Slow%20Thunder%20-%20Official%20Trailer&url=https%3A%2F%2Fyoutu.be%2Fabcdefghijk'); pg.wait_for_timeout(2500); ok('from cold, a video',title()=='Slow Thunder',title())
    print([e for e in pg.errs if '404' not in e][:4]); b.close()
