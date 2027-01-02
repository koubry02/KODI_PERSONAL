"""Add-ons go off at the next start, never while Kodi runs (resources/lib/addonswitch.py).
Run: python3 _tools/stub/tests/addonswitch.py"""
import os
import re
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')
sys.path[:0] = [os.path.join(HERE, '..'), SRC]
import stubs  # noqa: E402,F401
from resources.lib import addonswitch, tabs  # noqa: E402

folder = tempfile.mkdtemp()
addonswitch.xbmcvfs.translatePath = lambda p: folder
db = sqlite3.connect(os.path.join(folder, 'Addons33.db'))
db.execute("CREATE TABLE installed (id INTEGER PRIMARY KEY, addonID TEXT UNIQUE, enabled BOOLEAN, disabledReason INTEGER NOT NULL DEFAULT 0)")
ALL = ('plugin.video.youtube', 'script.service.sponsorblock', 'pvr.iptvsimple')
db.executemany('INSERT INTO installed (addonID, enabled) VALUES (?, 1)', [(a,) for a in ALL])
db.commit()


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def kept():
    return [r[0] for r in db.execute('SELECT enabled FROM installed ORDER BY id')]


live, calls, setting = dict.fromkeys(ALL, True), [], {'parked_addons': ''}


def call(method, **params):
    if method == 'Addons.SetAddonEnabled':
        calls.append((params['addonid'], params['enabled']))
        live[params['addonid']] = params['enabled']
        return {}
    return {'result': {'addon': {'enabled': live[params['addonid']]}}}


tabs._call = call
addon = type('A', (), {'getSetting': lambda s, k: setting[k], 'setSetting': lambda s, k, v: setting.update({k: v})})()
quiet = lambda *a: None     # noqa: E731
tabs.hidden = lambda: {tabs.YOUTUBE_SLOT, tabs.LIVETV_SLOT}
tabs.sync_addons(addon, quiet)
check('not set up: Python add-ons at the next start, Live TV at once', (calls, kept()), ([('pvr.iptvsimple', False)], [0, 0, 1]))
tabs.sync_addons(addon, quiet)
check('asked again: nothing new', (len(calls), kept()), (1, [0, 0, 1]))
tabs.hidden = lambda: {tabs.LIVETV_SLOT}
tabs.sync_addons(addon, quiet)
check('signed in meanwhile: stays on', (kept(), setting['parked_addons']), ([1, 1, 1], 'pvr.iptvsimple'))
check('no Addons database: no fault', addonswitch.set_later('x', False), False)

# Nobody switches one off the old way.
bad = []
for base, _dirs, names in os.walk(SRC):
    for name in names:
        if name.endswith('.py'):
            with open(os.path.join(base, name), encoding='utf-8') as fh:
                text = fh.read()
            for found in re.finditer(r"SetAddonEnabled[^)]*?['\"]?enabled['\"]?\s*[:=]\s*False", text, re.S):
                bad.append(name)
check('only Live TV is switched off while Kodi runs', sorted(bad), ['tabs.py'])      # and livetv.py, for the same one
print('all fine')
