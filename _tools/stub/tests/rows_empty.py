# -*- coding: utf-8 -*-
"""A Trakt row that TMDb Helper answers with an error (it does that for an empty
list too): python3 _tools/stub/tests/rows_empty.py"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
import types  # noqa: E402
sys.modules.setdefault("xbmcplugin", types.ModuleType("xbmcplugin"))
from resources.lib import rows, watching      # noqa: E402

folder = tempfile.mkdtemp() + '/'
rows.folder = lambda: folder
rows._reload_stamp = lambda: 'r2'
LIST = 'plugin://plugin.video.themoviedb.helper/?info=trakt_watchlist&tmdb_type=both'
NEXT = 'plugin://plugin.video.themoviedb.helper/?info=trakt_nextepisodes&tmdb_type=tv'
BROWSE = 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie'
ONE = [{'file': 'plugin://x/?a=1', 'label': 'A'}]
bad = []


def check(name, ok):
    print('ok  ' if ok else 'BAD ', name)
    bad.extend([] if ok else [name])


def fresh(files=ONE):
    rows.save('r', {'time': int(time.time()) - 7200, 'reload': 'r1', 'files': files})


answer = {}
rows._directory = lambda path: answer['row']
watching.nothing_on_watchlist = lambda: answer['none']
watching.linked = lambda: answer['linked']
rows._trakt_answers = lambda: answer['up']

answer.update(row=None, none=True, linked=True, up=True)
fresh()
entry, changed = rows.refresh('r', LIST)
check('an empty watchlist is shown empty at once', entry['files'] == [] and changed)
check('and is not asked again right away', not rows.stale(rows.load('r'), LIST, 'r2'))
answer.update(none=False)
fresh()
entry, changed = rows.refresh('r', LIST)
check('Trakt away: the titles stay', entry['files'] == ONE and not changed)
check('and it waits before asking again', not rows.stale(rows.load('r'), LIST, 'r2'))
left = rows.ttl(LIST) - (time.time() - rows.load('r')['time'])
check('about ten minutes', 500 < left <= 600)
check('but not when the history changes', rows.stale(rows.load('r'), LIST, 'r3'))
answer.update(row=ONE + ONE)
entry, changed = rows.refresh('r', LIST)
check('titles again: shown', len(entry['files']) == 2 and changed and not entry.get('empty'))
answer.update(row=None)
fresh()
check('another Trakt row: kept the first time', rows.refresh('r', NEXT)[0]['files'] == ONE)
check('believed the second time', rows.refresh('r', NEXT)[0]['files'] == [])
answer.update(up=False)
fresh()
rows.refresh('r', NEXT)
check('not while Trakt is away', rows.refresh('r', NEXT)[0]['files'] == ONE)
answer.update(up=True, linked=False)
check('nor without a sign-in', rows.refresh('r', NEXT)[0]['files'] == ONE)
os.remove(folder + 'r.json')
check('never fetched: nothing is written', rows.refresh('r', LIST)[0] is None and rows.load('r') is None)
for got in (None, []):
    answer.update(row=got, linked=True)
    fresh()
    check('a browse row that fails ({}) stays'.format(got), rows.refresh('r', BROWSE)[0]['files'] == ONE)
sys.exit(1 if bad else 0)
