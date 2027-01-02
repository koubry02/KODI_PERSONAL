"""Broken files and odd answers: nothing Lune reads may stop it. Every file it keeps is
replaced by rubbish, one kind after the other, and everything that reads one is called."""
import builtins
import io
import json
import os
import sys
import tempfile
import time
import traceback
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')
sys.path[:0] = [os.path.dirname(HERE), SETUP]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
import xbmc  # noqa: E402
import xbmcvfs  # noqa: E402
ROOM = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(ROOM, p.replace('special://', ''))
from resources.lib import hearts, history, marks, match, news, phone, quicksearch, ratings, rows, season, tabs, taste, tickers, watching  # noqa: E402

JUNK = ['', '{', 'null', '[]', '{}', '5', '"x"', '[null]', '[[1, 2], "a"]', '{"files": null}', '{"files": 7, "time": "x"}',
        '{"files": [null, 5, "x", {}], "time": null, "reload": 4}',
        json.dumps({k: None for k in ('items', 'hidden', 'follow', 'on', 'off', 'swipes', 'watched', 'phones', 'seen', 'movie', 'show', 'at', 'files')}),
        json.dumps({k: 3 for k in ('items', 'hidden', 'follow', 'on', 'off', 'swipes', 'watched', 'phones', 'seen', 'movie', 'show', 'at', 'files')}),
        json.dumps({k: [1, None] for k in ('items', 'hidden', 'follow', 'on', 'off', 'swipes', 'watched', 'phones', 'seen', 'movie', 'show', 'at')}),
        json.dumps({k: {'a': None, 'b': 3, 'show:8': []} for k in ('items', 'hidden', 'follow', 'on', 'off', 'swipes', 'phones', 'seen', 'movie', 'show')}),
        '\x00\x01\x02', '{"files": [{"file": "plugin://x/?tmdb_type=tv&tmdb_id=8"}]}' + ' ' * 9]
real_open, rubbish = builtins.open, ['']


def open_(path, mode='r', *a, **k):
    if 'r' in mode and str(path).startswith(ROOM) and str(path).endswith('.json'):
        return io.BytesIO(rubbish[0].encode()) if 'b' in mode else io.StringIO(rubbish[0])
    return real_open(path, mode, *a, **k)


builtins.open = open_
real_stat = os.stat
os.stat = lambda p, *a, **k: real_stat(HERE) if str(p).startswith(ROOM) and str(p).endswith('.json') else real_stat(p, *a, **k)
quiet = lambda *a: None  # noqa: E731
watching.linked, watching._ask = lambda: False, lambda *a: None
rows._directory = lambda *a: None
xbmc.Monitor = lambda: type('M', (), {'waitForAbort': lambda s, x=0: True, 'abortRequested': lambda s: True})()
EP = {'type': 'episode', 'title': 'E', 'season': 1, 'episode': 2, 'file': 'plugin://x/?info=play&tmdb_type=tv&tmdb_id=8&season=1&episode=2'}


def mind():
    b = match.Brain(quiet)
    b.likes('tv'), b.languages(), b.known(['tv'], 'tv'), b.unswiped('tv', 'movie:1')
    b.swiped('tv', {'key': 'movie:1', 'g': ['drama']}, 1)
    b.save()


READERS = {
    'continue watching': lambda: (watching.load(), watching.merge([dict(EP)], {}), watching.redraw(quiet), watching.hide('show:8'),
                                  watching.note('show:8', dict(EP), 900, 2400)),
    'history': lambda: (history.waiting(), history.ticks([dict(EP)]), history.lay([dict(EP)]), history.played('show:8', dict(EP))),
    'watchlist': lambda: (hearts.load(), hearts._LISTED.__setitem__(0, None), hearts.listed(), hearts.lay('for-you-watchlist', [dict(EP)])),
    'ratings': lambda: (ratings.Store(rows.folder()).get('movie:1'), ratings.Store(rows.folder()).get('home:movie:1').get('date')),
    'rows': lambda: [(e, rows.stale(e, 'plugin://x/?info=trakt_ondeck'), rows.prepare('r', 'x', e) if e else 0)
                     for e in [rows.load('for-you-watchlist')]],
    'seasons': lambda: (season._MEMORY.clear(), season.kept('8', 1), season.told(dict(EP)), season.after('8', 1, 2), season.marked('show:8', quiet)),
    'match': mind,
    'surprise me': lambda: (taste.picks('movie', quiet), taste.shown(['movie:1'])),
    'phone': lambda: phone.load() if hasattr(phone, 'load') else phone.Phones(quiet).data,
    'news': lambda: news.News(os.path.join(ROOM, 'news.json'), lambda f: None, quiet).due(),
    'search': lambda: [getattr(quicksearch, n)() for n in ('recent', '_recent', 'recents') if hasattr(quicksearch, n)],
    'credits': lambda: tickers.Credits(None, quiet, None)._load().get('x'),
}
bad = []
for name, read in READERS.items():
    for text in JUNK:
        rubbish[0] = text
        try:
            read()
        except Exception as exc:
            where = traceback.extract_tb(exc.__traceback__)[-1]
            line = '{} on {!r:.60}: {!r:.90} ({}:{})'.format(name, text, exc, os.path.basename(where.filename), where.lineno)
            if line.partition(': ')[2] not in [b.partition(': ')[2] for b in bad]:
                bad.append(line)
builtins.open, os.stat = real_open, real_stat

# titles that are not what one expects
ODD = [{}, {'file': None}, {'file': 'x', 'type': None, 'title': None, 'label': None, 'art': None, 'plot': None},
       {'file': 'x', 'type': 'movie', 'year': 'abc', 'rating': 'n/a', 'votes': '1,234', 'runtime': '', 'genre': None, 'uniqueid': None},
       {'file': 'x', 'type': 'episode', 'season': None, 'episode': '3', 'resume': {'position': None}, 'firstaired': '0000-00-00'},
       {'file': 'x', 'type': 'movie', 'premiered': '31/12/2026', 'genre': 'Drama', 'studio': '', 'customproperties': {'a': None, 'b': 3}},
       {'file': 'x', 'type': 'tvshow', 'title': '[B]x[/B]\n$INFO[x]', 'plot': 'word' * 4000, 'art': {'poster': None, 'fanart': ''}, 'premiered': '1850-01-01'}]
for f in ODD:
    for name, use in (('a card', lambda: rows.record(f)), ('its key', lambda: ratings.title_key(f)), ('its date', lambda: (ratings.date_text(f), ratings.tag_text(f))),
                      ('a row of it', lambda: rows.prepare('odd', 'x', {'files': [f]})), ('its story', lambda: season.told(f))):
        try:
            use()
        except Exception as exc:
            where = traceback.extract_tb(exc.__traceback__)[-1]
            if name != 'a card' or f.get('file'):           # without an address it is left out of the row
                bad.append('{} of {!r:.70}: {!r:.90} ({}:{})'.format(name, f, exc, os.path.basename(where.filename), where.lineno))
for line in bad:
    print('WRONG', line)
print('all fine' if not bad else '{} wrong'.format(len(bad)))
sys.stdout.flush()
time.sleep(.2)
os._exit(1 if bad else 0)
