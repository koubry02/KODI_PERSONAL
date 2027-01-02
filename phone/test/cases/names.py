import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *
ok=lambda n,g,x='':print('ok  ' if g else 'WRONG',n,x)
AND='Mozilla/5.0 (Linux; Android 16; SM-S938B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36'
with sync_playwright() as p:
  for who,ua in (('iPhone',None),('Android',AND)):
    b,c,pg=phone(p,ua) if ua else phone(p); pg.goto('http://localhost:8787/'); link(pg,'.sheet.in, .big'); pg.wait_for_timeout(1500)
    for _ in range(3):
        if pg.locator('.sheet input').count() or not pg.locator('.big').count(): break
        pg.locator('.big').last.click(); pg.wait_for_timeout(2500)
    I='.sheet input'; ok(who+': first name asked',pg.locator(I).count()==1); pg.wait_for_timeout(500); pg.locator(I).tap(); pg.keyboard.type('Sara Lind',delay=30); ok(who+': every letter',pg.input_value(I)=='Sara Lind',pg.input_value(I))
    pg.keyboard.press('Backspace'); ok(who+': delete',pg.input_value(I)=='Sara Lin'); pg.locator('.sheet .big').first.tap(); pg.wait_for_timeout(1800)
    if pg.locator('.sheet .big').count(): pg.locator('.sheet .big').last.tap(); pg.wait_for_timeout(700)
    pg.locator('#home .gear').tap(); pg.wait_for_timeout(700); ok(who+': saved','Sara Lin' in pg.locator('.sheet').text_content()); pg.locator('.sheet .line-item').first.tap(); pg.wait_for_timeout(900)
    pg.locator(I).tap(); pg.keyboard.press('End'); pg.keyboard.type('x9é',delay=30); ok(who+': changed in Settings',pg.input_value(I)=='Sara Linx9é',pg.input_value(I)); pg.keyboard.press('Enter'); pg.wait_for_timeout(700); ok(who+': Enter saves',pg.locator('.sheet').count()==0)
    pg.locator('#home .gear').tap(); pg.wait_for_timeout(700); ok(who+': saved again','Sara Linx9é' in pg.locator('.sheet').text_content()); pg.touchscreen.tap(200,60); pg.wait_for_timeout(700)
    pg.locator('#to-find').tap(); pg.wait_for_timeout(500); pg.locator('#q').tap(); pg.wait_for_timeout(200); pg.keyboard.type('salt',delay=30); ok(who+': search',pg.input_value('#q')=='salt'); pg.wait_for_timeout(500); pg.locator('.find button').first.tap(); pg.wait_for_timeout(200); pg.keyboard.type('tide',delay=30); ok(who+': clear and go on',pg.input_value('#q')=='tide',pg.input_value('#q')); pg.keyboard.press('Enter')
    pg.locator('#to-remote').tap(); pg.wait_for_timeout(600); open('/tmp/faketv/keyboard','w').close(); pg.wait_for_selector(I,timeout=9000); pg.wait_for_timeout(600); pg.locator(I).tap(); pg.keyboard.type('night',delay=30); ok(who+': text for the TV',pg.input_value(I)=='night'); os.remove('/tmp/faketv/keyboard'); pg.wait_for_timeout(2500)
    print([e for e in pg.errs if '404' not in e][:3]); b.close()
