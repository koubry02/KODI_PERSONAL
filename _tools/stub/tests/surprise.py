"""Surprise me: from what you like, never what you know already, and anything when asked."""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'src', 'service.kodipersonal.setup'))
import types
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
from resources.lib import hearts, history, rows, surprise, ui  # noqa: E402


def film(n, title='', rating=8.0, kind='movie', **more):
    return dict({'title': title or 'T{}'.format(n), 'label': title or 'T{}'.format(n), 'type': 'movie' if kind == 'movie' else 'tvshow',
                 'rating': rating, 'uniqueid': {'tmdb': str(n)},
                 'file': 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type={}&tmdb_id={}'.format(kind, n)}, **more)


ROWS = {'for-you-recently-watched': {'files': [
            film(1, 'Dune'), film(2, 'Heat'),
            dict(film(50, 'Pilot', kind='tv'), type='episode', showtitle='Dark', season=1, episode=1)]},
        'watchlist-movies': {'files': [film(3, 'Alien')]}}
rows.load = ROWS.get
hearts.listed = lambda: {'movie:3'}
history.waiting = lambda: []
asked = []


def rpc(method, params):
    path = params['directory']
    asked.append(path)
    if 'recommendations' in path:
        n = path.split('tmdb_id=')[1].split('&')[0]
        return {'result': {'files': {
            '1': [film(2, 'Heat'), film(10), film(11, rating=4.0), film(3, 'Alien'), film(12, playcount=1)],
            '2': [film(10), film(13)], '3': [film(14)],
            '50': [film(60, kind='tv')]}[n]}}
    return {'result': {'files': [film(99), film(98, playcount=2)]}}


own = {}
surprise._own = lambda k, v=None: own.get(k, 'false') if v is None else own.__setitem__(k, v)
s = surprise.Surprise(lambda *a: None, rpc)
pool = {surprise.Surprise._tmdb_id(f): (why, much) for f, why, much in s._alike('movie')}
assert set(pool) == {'10', '13', '14'}, pool                    # not seen, not listed, not badly rated
assert pool['10'][1] > max(pool['13'][1], pool['14'][1])        # two of yours agree on it
assert pool['14'][0] == 'Because Alien is on your Watchlist' and pool['13'][0] == 'Because you watched Heat'
assert [(p[0]['title'], p[1]) for p in s._alike('tv')] == [('T60', 'Because you watched Dark')]

# The whole way: "Another one" never shows the same again, then falls back to anything.
shown = []
ui.select = lambda *a, **k: 0
ui.card = lambda title, *a, **k: (shown.append((title, k['kicker'])), 1 if len(shown) < 4 else 2)[1]
s.open()
assert Counter(t for t, _w in shown) == Counter({'T10': 1, 'T13': 1, 'T14': 1, 'T99': 1}) and shown[-1] == ('T99', 'Surprise me')

# "No preference" is as it was before.
own['surprise_any'] = 'true'
del asked[:], shown[:]
t = surprise.Surprise(lambda *a: None, rpc)
ui.card = lambda title, *a, **k: (shown.append(title), 2)[1]
t.open()
assert shown == ['T99'] and not [a for a in asked if 'recommendations' in a]
print('surprise: ok')
