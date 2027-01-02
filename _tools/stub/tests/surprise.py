"""Surprise me: your taste first, never what you know already, nothing twice, and anything when asked."""
import os
import random
import sys
import tempfile
import time
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'src', 'service.kodipersonal.setup'))
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
import xbmcvfs  # noqa: E402
xbmcvfs.translatePath = lambda p, d=tempfile.mkdtemp(): os.path.join(d, os.path.basename(p.rstrip('/')))
from resources.lib import hearts, history, match, ratings, rows, surprise, taste, ui, watching  # noqa: E402

bad = []


def check(name, got, wanted=True):
    print('ok' if got == wanted else 'WRONG', name, '' if got == wanted else '{!r} is not {!r}'.format(got, wanted))
    if got != wanted:
        bad.append(name)


random.seed(4)
GENRES = ['thriller', 'crime', 'mystery', 'drama', 'comedy', 'romance', 'family', 'animation', 'horror', 'science-fiction']
NOW = time.strftime('%Y-%m-%dT00:00:00.000Z')


def film(n, genres, rating=7.8, votes=9000, title=''):
    return {'title': title or 'F%d' % n, 'year': 2019, 'ids': {'tmdb': n, 'imdb': 'tt%07d' % n, 'trakt': n}, 'genres': genres, 'rating': rating,
            'votes': votes, 'language': 'en', 'runtime': 110, 'released': '2019-01-01', 'overview': 'x'}


WORLD = [film(n, random.sample(GENRES, 2), 6 + n * 7 % 30 / 10.0, 9000 if n % 9 else 20) for n in range(1000, 1400)]
MINE = [film(n, ['thriller', 'crime'], title='Mine %d' % n) for n in range(1, 31)]


def trakt(path, *a):
    if 'watched/movies' in path:
        return [{'movie': m, 'plays': 1, 'last_watched_at': NOW} for m in MINE]
    if 'related' in path:
        n = int(path.split('/')[1].strip('t'))
        near = [x for x in WORLD if 'thriller' in x['genres'] or 'crime' in x['genres']]
        return [MINE[n % 30]] + random.Random(n).sample(near, 8) + random.Random(n).sample(WORLD, 20)
    if 'recommendations/movies' in path:
        return random.Random(1).sample(WORLD, 40)
    return []


watching.linked, watching._ask = lambda: True, trakt
hearts.listed, history.waiting = lambda: {'movie:1005'}, lambda: []
quiet = lambda *a: None  # noqa: E731

one = match.Brain(quiet)
one.data['swipes'] = {'phone': {'movie:1007': [match.NO, [], int(time.time())], 'movie:1010': [match.SEEN_BAD, [], 1]}}
taste.borrow(lambda: one)
first = taste.row(quiet)
keys = [ratings.title_key(f) for f in first]
facts = {'movie:%d' % x['ids']['tmdb']: x for x in WORLD}
check('a full row', len(first), 20)
check('nothing watched, saved or refused', [k for k in keys if k not in facts or k in ('movie:1005', 'movie:1007', 'movie:1010')], [])
check('nothing weak, nothing nobody heard of', [k for k in keys if facts[k]['rating'] < 6.7 or facts[k]['votes'] < 250], [])
yours = sum(bool({'thriller', 'crime'} & set(facts[k]['genres'])) for k in keys)
check('mostly your kind ({} of 20)'.format(yours), yours >= 15)
check('but not one thing only', len({g for k in keys for g in facts[k]['genres']}) >= 6)
check('it says why', sum(f['why'].startswith('Mine') for f in first) >= 10)
card = rows.record(first[0])
check('a whole card', (bool(card[3].get('landscape')), card[0].startswith('plugin://plugin.video.themoviedb.helper/?info=play')), (True, True))
second = [ratings.title_key(f) for f in taste.row(quiet)]
check('tomorrow: others', len(set(second) & set(keys)) <= 4)
for _day in range(8):
    week = taste.row(quiet)
check('after many days: still a full row', len(week), 20)
began = time.time()
check('asked again soon: from the disk', (len(taste.picks('movie', quiet)) >= 20, time.time() - began < .2), (True, True))

own, shown, asked = {}, [], []


def rpc(method, params):
    asked.append(params['directory'])
    return {'result': {'files': [{'title': 'Any', 'label': 'Any', 'type': 'movie', 'uniqueid': {'tmdb': '99'}, 'file': 'x?tmdb_type=movie&tmdb_id=99'},
                                 {'title': 'Saved', 'label': 'Saved', 'type': 'movie', 'uniqueid': {'tmdb': '1005'}, 'file': 'x?tmdb_type=movie&tmdb_id=1005'}]}}


surprise._own = lambda k, v=None: own.get(k, 'false') if v is None else own.__setitem__(k, v)
ui.select = lambda *a, **k: 0
ui.card = lambda title, *a, **k: (shown.append((title, k['kicker'])), 1 if len(shown) < 50 else 2)[1]
surprise.Surprise(quiet, rpc).open()
check('fifty times Another one: never the same', len({t for t, _w in shown}), 50)
check('and why', shown[0][1].startswith('Because you watched Mine') or shown[0][1] == 'Picked for you')

own['surprise_any'] = 'true'
del shown[:], asked[:]
ui.card = lambda title, *a, **k: (shown.append((title, k['kicker'])), 2)[1]
surprise.Surprise(quiet, rpc).open()
check('anything goes: any good title, but not one you saved', shown, [('Any', 'Surprise me')])

own['surprise_any'] = 'false'
watching.linked = lambda: False
taste.borrow(None)
taste._MIND[0] = None
os.remove(taste._file())
os.remove(match._file()) if os.path.exists(match._file()) else None
rows._directory = lambda *a: None
rows.load = lambda row: None
del shown[:]
surprise.Surprise(quiet, rpc).open()
check('nothing known, nobody answers: any good title', shown, [('Any', 'Surprise me')])
print('all fine' if not bad else '{} wrong'.format(len(bad)))
sys.exit(1 if bad else 0)
