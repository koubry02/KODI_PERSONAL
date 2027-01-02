"""Every page of the phone app, on three sizes: measured, looked at for faults, one sheet
of pictures each (/tmp/lune_shots/phone-<size>.png).  sh phone/test/run.sh tour"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

SIZES = {'iphone': (440, 956), 'small': (375, 667), 'galaxy': (412, 915)}
# What a page must never have: words cut by the edge, things on top of each other, taps too small.
LOOK = """() => {
  const out = [], W = innerWidth, seen = (e) => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight) return null; const s = getComputedStyle(e); return s.visibility === 'hidden' || +s.opacity === 0 ? null : r; };
  if (document.documentElement.scrollWidth > W + 1) out.push('wider than the phone: ' + document.documentElement.scrollWidth);
  const top = [...document.querySelectorAll('.match,.page,.veil.in,.camera')].pop() || document.querySelector('.tab.here') || document.body;
  for (const e of top.querySelectorAll('button,a')) { const r = seen(e); if (!r || e.closest('.row')) continue;
    const x = Math.min(W - 2, Math.max(1, r.x + r.width / 2)), y = r.y + r.height / 2;
    if (r.right < 0 || r.left > W || y < 0 || y > innerHeight) continue;
    if (r.width < 32 || r.height < 32) out.push('small to tap: ' + (e.getAttribute('aria-label') || e.textContent || e.className).trim().slice(0, 30) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
    if (!(e.getAttribute('aria-label') || e.textContent || '').trim()) out.push('a button without a name: ' + e.className); }
  for (const e of top.querySelectorAll('h1,h2,b,strong,button span,p')) { const r = seen(e); if (r && !e.closest('.row') && (r.right > W + 1 || r.left < -1)) out.push('over the edge: ' + e.textContent.slice(0, 30)); }
  for (const e of top.querySelectorAll('img')) if (e.complete && !e.naturalWidth && seen(e) && getComputedStyle(e).display !== 'none') out.push('a picture is missing');
  return [...new Set(out)].slice(0, 8); }"""


def tour(pg):
    at = lambda sel: pg.locator(sel).first
    yield 'for you', None, '#home .row', 1500
    yield 'for you, down', lambda: pg.evaluate("document.querySelector('#home .scroll').scrollTop=900"), '#home .row', 300
    yield 'a card held', lambda: (pg.evaluate("document.querySelector('#home .scroll').scrollTop=0"), pg.wait_for_timeout(200), at('#home .wide').click(button='left', delay=700)), '.sheet.in, .page', 1200
    yield 'watchlist', lambda: (pg.evaluate("window.lune.back()"), pg.wait_for_timeout(450), pg.click('#to-list')), '.tab.here', 300
    yield 'search', lambda: pg.click('#to-find'), '#q', 300
    yield 'search, typed', lambda: pg.fill('#q', 'coast'), '.hit', 900
    yield 'search, nothing', lambda: pg.fill('#q', 'zzqq'), '.empty', 900
    yield 'a series', lambda: (pg.fill('#q', 'glass'), pg.wait_for_selector('.hit'), at('.hit button').click()), '.page .big', 900
    yield 'its episodes', lambda: pg.evaluate("document.querySelector('.page .scroll').scrollTop=430"), '.epline', 1200
    yield 'remote', lambda: (pg.evaluate("window.lune.back()"), pg.wait_for_timeout(450), pg.click('#to-remote')), '#remote .control', 400
    yield 'remote, buttons', lambda: pg.locator('#remote .switch button').nth(1).click(), '[data-k=up]', 400
    yield 'subtitles', lambda: (pg.locator('#remote .switch button').nth(0).click(), pg.wait_for_timeout(300), pg.get_by_role('button', name='Subtitles').first.click()), '.sheet.in', 900
    yield 'settings', lambda: (pg.evaluate("window.lune.back()"), pg.wait_for_timeout(450), pg.click('#to-home'), pg.wait_for_timeout(300), at('#home .head button').click()), '.sheet.in, .page', 600
    yield 'match', lambda: (pg.evaluate("window.lune.back()"), pg.wait_for_timeout(450), pg.click('#to-list'), pg.wait_for_timeout(300), pg.get_by_text('Match').first.click()), '.match, .sheet.in', 1200


wrong = 0
with sync_playwright() as p:
    for name, (w, h) in SIZES.items():
        b, c, pg = phone(p)
        pg.set_viewport_size({'width': w, 'height': h})
        pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.set_default_timeout(6000)
        shots, last = [], 0
        for stop, go, wanted, most in tour(pg):
            began, state = time.time(), ''
            try:
                if go: go()
                went = time.time()
                pg.wait_for_selector(wanted, state='visible')
                ms = (time.time() - went) * 1000
                if ms > most: state = 'slow, {} ms allowed'.format(most)
            except Exception as exc:
                ms, state = (time.time() - began) * 1000, str(exc).split('\n')[0][:110]
            pg.wait_for_timeout(500)
            shots.append('/tmp/lune_shots/{}-{}.png'.format(name, len(shots))); pg.screenshot(path=shots[-1])
            odd = pg.evaluate(LOOK) + [e[:140] for e in pg.errs[last:] if not re.search('404|ERR_|WebSocket|Failed to load', e)]
            last = len(pg.errs)
            wrong += bool(state or odd)
            print('{} {:7} {:16} {:5.0f} ms {}'.format('ok   ' if not state and not odd else 'WRONG', name, stop, ms, state))
            for line in odd: print('        ' + line)
        sheet(shots[:7], '/tmp/lune_shots/phone-{}-1.png'.format(name), 300); sheet(shots[7:], '/tmp/lune_shots/phone-{}-2.png'.format(name), 300)
        b.close()
print('{} wrong; pictures in /tmp/lune_shots/phone-*.png'.format(wrong))
sys.exit(1 if wrong else 0)
