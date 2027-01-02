"""Match: suggestions from what you like, two people who converge, and an end within a minute or two."""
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
from resources.lib import hearts, history, match, watching  # noqa: E402

random.seed(5)
G = ['thriller', 'crime', 'mystery', 'drama', 'comedy', 'romance', 'family', 'animation', 'horror', 'science-fiction', 'action', 'fantasy']
now = time.strftime('%Y-%m-%dT00:00:00.000Z')


def film(n, genres, rating=7.8, votes=9000, lang='en', out='2019-01-01', runtime=110):
    return {'title': 'F{}'.format(n), 'year': 2019, 'ids': {'tmdb': n, 'imdb': 'tt{:07d}'.format(n), 'trakt': n}, 'genres': genres,
            'rating': rating, 'votes': votes, 'language': lang, 'runtime': runtime, 'released': out, 'overview': 'x'}


WORLD = {n: film(n, random.Random(n).sample(G, 3), 6 + (n * 7 % 30) / 10.0) for n in range(1000, 1500)}
WORLD[1499] = film(1499, ['thriller', 'crime'], out='2099-01-01')
MINE = [film(n, ['thriller', 'crime'] if n % 3 else ['thriller', 'mystery']) for n in range(1, 31)]
asked, told = [], []


def trakt(path, method='GET', body=None):
    asked.append(path)
    if path.startswith('sync/watched/shows') or path.startswith('shows') or 'recommendations/shows' in path:
        shows = [dict(film(n, random.Random(n).sample(G, 3), 7.6 + n % 9 / 10.0), first_aired='2015-01-01') for n in range(3000, 3120)]
        return [{'plays': 12, 'last_watched_at': now, 'show': dict(m, ids=dict(m['ids'], tmdb=m['ids']['tmdb'] + 5000))} for m in shows[:9]] if 'watched' in path and 'sync' in path else shows[10:70]
    if path.startswith('sync/watched/movies'):
        return [{'plays': 1, 'last_watched_at': now, 'movie': m} for m in MINE]
    if path.startswith('sync/'):
        return []
    if '/related' in path:
        n = int(path.split('/')[1].replace('tt', ''))
        want = set((WORLD.get(n) or MINE[(n - 1) % 30])['genres'])
        near = sorted(WORLD.values(), key=lambda m: (-len(want & set(m['genres'])), (m['ids']['tmdb'] * 31 + n * 17) % 97))
        return near[:30]
    if path.startswith('recommendations'):
        return list(WORLD.values())[:40]
    return [m for m in WORLD.values() if 'comedy' in m['genres']][:60] if 'genres=comedy' in path else []


watching._ask, watching.linked = trakt, lambda: True
watching.tell = lambda path, body: told.append((path, body))
hearts.listed, history.waiting = lambda: {'movie:1003'}, lambda: []
heard = []
PHONES = ['me', 'she']
clock = [time.time()]
match.time = types.SimpleNamespace(time=lambda: clock[0], strftime=time.strftime, localtime=lambda *a: time.localtime(*a) if a else time.struct_time((2026, 1, 1, 20, 0, 0, 3, 1, 0)),
                                   mktime=time.mktime, strptime=time.strptime)
new = lambda: match.Match(lambda *a: None, lambda: [('me', 'Yassine'), ('she', 'Sara'), ('kid', 'Adam')], lambda make: heard.extend((p, make(p)) for p in PHONES if make(p)))
genres = lambda c: set(WORLD[int(c['id'])]['genres'])

# Alone: what comes is what he watches, never what he knows, never bad, never unreleased.
m = new()
got = m.do('me', {'do': 'in', 'k': 'movie'})
cards = got['cards'] + m.do('me', {'do': 'more', 'n': 8})['cards']
assert len(cards) == 13 and len({c['id'] for c in cards}) == 13
assert sum(bool(genres(c) & {'thriller', 'crime', 'mystery'}) for c in cards) >= 11, [genres(c) for c in cards]
assert all(WORLD[int(c['id'])]['rating'] >= match.QUALITY and c['id'] not in ('1003', '1499') for c in cards)
assert cards[0]['p'].startswith('https://images.metahub.space/') and any(c.get('why', '').startswith('F') for c in cards)
assert not got['all'] and not got['who']

# A mood changes the table, and "seen, not for me" and "seen, loved it" are never shown again.
light = m.do('me', {'do': 'set', 'k': 'movie', 'mood': 'light'})['cards'] + m.do('me', {'do': 'more', 'n': 8})['cards']
assert sum('comedy' in genres(c) for c in light) >= 8, [genres(c) for c in light]
m.do('me', {'do': 'v', 'id': light[0]['id'], 'v': 3, 'n': 1, 'k': 'movie'})
m.do('me', {'do': 'v', 'id': light[1]['id'], 'v': 4, 'n': 1})
m.do('me', {'do': 'undo'})
m.do('me', {'do': 'out'})
assert told == [('sync/history', {'movies': [{'ids': {'tmdb': int(light[0]['id'])}, 'watched_at': 'released'}]})], told
assert 'movie:' + light[0]['id'] in m.brain.known(['me']) and 'movie:' + light[1]['id'] not in m.brain.data['swipes']['me']


def play(taste, people, slow=3.0, seed=1):
    """People with a taste swipe. How it ended: (seconds, swipes each, card, how)."""
    rnd, m = random.Random(seed), new()
    m.brain = match.Brain(lambda *a: None)
    m.brain.data = {'at': clock[0], 'watched': [dict(match.from_trakt('movie', x), w=1.0) for x in MINE], 'swipes': {}}
    began, hands, swipes, over = clock[0], {}, 0, None
    for p in people:
        got = m.do(p, {'do': 'in', 'k': 'movie', 'all': 1 if len(people) > 1 else 0})
        hands[p] = got['cards']
    while swipes < 60:
        for p in people:
            clock[0] += slow / len(people)
            if not hands[p]:
                hands[p] = m.do(p, {'do': 'more', 'n': 2})['cards']
            c = hands[p].pop(0)
            good = len(genres(c) & taste[p]) / 3.0
            got = m.do(p, {'do': 'v', 'id': c['id'], 'v': 1 if rnd.random() < good else 0, 'n': 1})
            for _ in range(40):                                     # its helpers are done
                room = m._room(p)
                if not room.growing:
                    break
                time.sleep(.005)
            swipes += 1
            if got.get('hit'):
                return clock[0] - began, swipes / len(people), got['hit'], 'both'
            hands[p] += got.get('cards', [])
            if got.get('last'):
                three = got['last']
                assert len(three) == 3
                ends = [m.do(q, {'do': 'pick', 'id': max(three, key=lambda c: len(genres(c) & taste[q]))['id']}) for q in people]
                assert ends[-1].get('hit') and ends[-1].get('end') and not any(e.get('hit') for e in ends[:-1])
                return clock[0] - began, swipes / len(people), ends[-1]['hit'], 'three'
    raise AssertionError('it never ended')


# Two with little in common: it still ends in time, on something that suits both.
taste = {'me': {'thriller', 'crime', 'mystery', 'action'}, 'she': {'romance', 'drama', 'mystery', 'comedy'}}
ends = [play(taste, ['me', 'she'], 3.0, n) for n in range(12)]
assert max(e[0] for e in ends) <= 80 and max(e[1] for e in ends) <= match.ENOUGH + 1, [e[:2] for e in ends]
assert sum(all(genres(e[2]) & t for t in taste.values()) for e in ends) >= 10, [genres(e[2]) for e in ends]
quick = sorted(e[0] for e in ends)[len(ends) // 2]
alone = [play(taste, ['me'], 3.5, n) for n in range(4)]
assert max(e[0] for e in alone) <= 80 and all(genres(e[2]) & taste['me'] for e in alone)
slow = play(taste, ['me', 'she'], 9.0, 3)                          # somebody who reads everything
assert slow[0] <= 125, slow[:2]

# Joining a table that is there, and what the others hear.
m, heard[:] = new(), []
m.do('she', {'do': 'in', 'k': 'movie', 'all': 1})
assert ('me', {'match': {'who': ['Sara'], 'can': ['Adam'], 'here': 0}}) in heard and m.live('me')['who'] == ['Sara']
got = m.do('me', {'do': 'in', 'k': 'show', 'all': 1})
assert got['k'] == 'movie' and got['who'] == ['Sara'] and got['all']
a = got['cards'][0]
m.do('she', {'do': 'v', 'id': a['id'], 'v': 1})
got = m.do('me', {'do': 'v', 'id': a['id'], 'v': 1})
assert got['hit']['id'] == a['id'] and [h for p, h in heard if p == 'she' and h['match'].get('hit')]
b = m.shared.next('me', 1)[0]
m.do('she', {'do': 'v', 'id': b['id'], 'v': 0})                    # she refused it: he does not see it
assert b['id'] not in [c['id'] for c in m.do('me', {'do': 'more', 'n': 8})['cards']]
# One goes away while the other waits for her tap: it does not wait for ever.
m.shared.spent = 999
three = m.do('me', {'do': 'v', 'id': m.shared.next('me', 1)[0]['id'], 'v': 1})['last']
assert m.do('me', {'do': 'pick', 'id': three[1]['id']})['waits'] == ['Sara']
del heard[:]
m.gone('she')
assert [h for p, h in heard if p == 'me' and h['match'].get('hit', {}).get('id') == three[1]['id']]
m.gone('me')
assert m.live()['who'] == []

# She has seen one and loved it: he can still want it, and the end says who did.
m = new()
got = m.do('she', {'do': 'in', 'k': 'movie', 'all': 1})
x = got['cards'][0]
m.do('she', {'do': 'v', 'id': x['id'], 'v': 3})
got = m.do('me', {'do': 'in', 'k': 'movie', 'all': 1})
assert x['id'] in [c['id'] for c in got['cards'][:3]] and not got['cards'][0].get('fans')
got = m.do('me', {'do': 'v', 'id': x['id'], 'v': 1})
assert got['hit']['fans'] == ['Sara']
m.gone('me'), m.gone('she')
again = m.do('she', {'do': 'in', 'k': 'movie'})['cards'] + m.do('she', {'do': 'more', 'n': 8})['cards']
assert x['id'] not in [c['id'] for c in again]                     # she never gets it again

# "Try again" turns away from what the three had in common, and ends sooner.
m = new()
m.do('me', {'do': 'in', 'k': 'movie'})
room = m._room('me')
room.spent = 999
three = m.do('me', {'do': 'v', 'id': room.next('me', 1)[0]['id'], 'v': 0})['last']
common = [g for g in G if sum(g in genres(c) for c in three) > 1]
# How much of it is in a title: this small library holds hardly anything without.
share = lambda l: sum(len(genres(c) & set(common)) for c in l) / len(l)
got = m.do('me', {'do': 'none'})
after = got['cards'] + m.do('me', {'do': 'more', 'n': 8})['cards']
assert common and not {c['id'] for c in after} & {c['id'] for c in three} and 40 <= got['heat'] <= 50
assert share(after) < share(three), (common, [genres(c) for c in after])

# He wants films, she switches to series: his switch stays, both are on the table,
# and the last three have one of each. When both only like the series, those win.
def differ(she_likes, he_likes):
    m = new()
    m.do('me', {'do': 'in', 'k': 'movie', 'all': 1})
    got = m.do('she', {'do': 'in', 'k': 'show', 'all': 1})
    assert got['k'] == 'movie'                                     # who joins starts with what is there
    del heard[:]
    hand = {'she': m.do('she', {'do': 'set', 'k': 'show'})['cards']}
    assert [h for p, h in heard if p == 'me' and h['match'].get('mixed') == ['Sara', 'show']] and m.shared.people['me']['kind'] == 'movie'
    hand['me'] = m.do('me', {'do': 'more', 'n': 4})['cards']
    first = {p: [c['k'] for c in hand[p]] for p in hand}
    for _ in range(40):
        for p, likes in (('me', he_likes), ('she', she_likes)):
            c = hand[p].pop(0) if hand[p] else m.do(p, {'do': 'more', 'n': 1})['cards'][0]
            clock[0] += 1.5
            got = m.do(p, {'do': 'v', 'id': c['id'], 'k': c['k'], 'v': 1 if likes(c) else 0, 'n': 1})
            if got.get('hit') or got.get('last'):
                return first, got
            hand[p] += got['cards']
    raise AssertionError('it never ended')


first, got = differ(lambda c: False, lambda c: False)
assert first['me'].count('movie') >= 3 and first['she'].count('show') >= 3, first
assert {c['k'] for c in got['last']} == {'movie', 'show'}, got['last']
first, got = differ(lambda c: c['k'] == 'show', lambda c: c['k'] == 'show')
assert got['hit']['k'] == 'show'
first, got = differ(lambda c: c['k'] == 'show', lambda c: c['k'] == 'movie')
assert {c['k'] for c in got['last']} == {'movie', 'show'}           # they never agree: they choose at the end

# Three people: one no does not end it for the others, two do; the most taps win.
PHONES.append('kid')
m = new()
for p in PHONES:
    m.do(p, {'do': 'in', 'k': 'movie', 'all': 1})
room = m.shared
a, b = room.next('me', 2)
for p, said in (('me', 1), ('she', 0)):
    m.do(p, {'do': 'v', 'id': a['id'], 'v': said})
    m.do(p, {'do': 'v', 'id': b['id'], 'v': 0})
assert 'movie:' + a['id'] not in room._refused() and 'movie:' + b['id'] in room._refused()
room.spent = 999
three = m.do('kid', {'do': 'v', 'id': room.next('kid', 1)[0]['id'], 'v': 0})['last']
m.do('me', {'do': 'pick', 'id': three[0]['id']}), m.do('she', {'do': 'pick', 'id': three[2]['id']})
assert m.do('kid', {'do': 'pick', 'id': three[2]['id']})['hit']['id'] == three[2]['id']
PHONES.pop()
m = new()

# She put the phone in her pocket: after a while it goes on with his tap.
import threading  # noqa: E402
match.PATIENCE = .05
m, ended, heard[:] = new(), [], []
m.came_to = ended.append
for p in PHONES:
    m.do(p, {'do': 'in', 'k': 'movie', 'all': 1})
m.shared.spent = 999
three = m.do('me', {'do': 'v', 'id': m.shared.next('me', 1)[0]['id'], 'k': 'movie', 'v': 0})['last']
m.do('me', {'do': 'pick', 'id': three[2]['id']})
time.sleep(.3)
assert ended and ended[0]['id'] == three[2]['id'] and {p for p, h in heard if h['match'].get('hit')} == {'me', 'she'}

# Everybody at once, from many threads, while people come and go.
m, bad = new(), []


def busy(p, n):
    rnd = random.Random(n)
    try:
        for i in range(40):
            got = m.do(p, {'do': 'in', 'k': rnd.choice(['movie', 'show']), 'all': 1}) if i % 13 == 0 else \
                m.do(p, rnd.choice([{'do': 'more', 'n': 2}, {'do': 'undo'}, {'do': 'none'}, {'do': 'set', 'k': rnd.choice(['movie', 'show']), 'mood': 'big'},
                                    {'do': 'out'}, {'do': 'pick', 'id': '1001', 'k': 'movie'}] + [{'do': 'v', 'id': c['id'], 'k': c['k'], 'v': rnd.choice([0, 1, 2, 3, 4]), 'n': 2}
                                                                                               for c in (last.get('cards') or [])[:3] * 3]))
            last = got or {}
    except Exception as exc:
        bad.append(repr(exc))
        raise


crowd = [threading.Thread(target=busy, args=(p, n)) for n, p in enumerate(['me', 'she', 'kid', 'me', 'she'])]
[t.start() for t in crowd], [t.join(60) for t in crowd]
assert not bad and not any(t.is_alive() for t in crowd), bad

# A new box: no Trakt, nothing watched. It still has something, from Home.
from resources.lib import rows  # noqa: E402
watching.linked = lambda: False
rows._directory = lambda path: None
rows.sources = lambda: {'movies-trending': 'x'}
rows.load = lambda r: {'files': [{'type': 'movie', 'title': 'H{}'.format(n), 'file': 'plugin://x/?tmdb_type=movie&tmdb_id={}'.format(7000 + n), 'uniqueid': {'tmdb': str(7000 + n)},
                                  'genre': ['Drama'], 'rating': 7.5, 'art': {}} for n in range(20)]} if r == 'movies-trending' else None
m = new()
m.brain = match.Brain(lambda *a: None)
m.brain.data = {'at': 0, 'watched': [], 'swipes': {}}
assert len(m.do('me', {'do': 'in', 'k': 'movie'})['cards']) == 5
watching.linked = lambda: True
m = new()

# Nonsense does nothing.
assert m.do('me', {'do': 'v', 'id': '1', 'v': 1}) is None and m.do('me', {'do': 'in', 'k': '../x', 'mood': 'zzz'})['mood'] == ''
assert m.do('me', {'do': 'v', 'id': '../../1', 'v': 9}).get('hit') is None and m.do('me', {'do': 'pick', 'id': 'x'})
print('match: ok ({:.0f} s in the middle for two, {:.0f} at most)'.format(quick, max(e[0] for e in ends)))
