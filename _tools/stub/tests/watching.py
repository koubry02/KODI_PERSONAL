"""Continue Watching: what is in the row, in which order, and what stays out
(resources/lib/watching.py). Run: python3 _tools/stub/tests/watching.py"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
from resources.lib import watching as w  # noqa: E402

FOLDER = tempfile.mkdtemp()
w._file = lambda: os.path.join(FOLDER, 'watching.json')
NOW = time.time()


def movie(n, pos=100):
    return {'type': 'movie', 'title': 'M%d' % n, 'file': 'plugin://x/?info=play&tmdb_type=movie&tmdb_id=%d' % n,
            'resume': {'position': pos, 'total': 6000}}


def episode(n, s, e):
    return {'type': 'episode', 'title': 'E', 'season': s, 'episode': e,
            'file': 'plugin://x/?info=play&tmdb_type=tv&tmdb_id=%d&season=%d&episode=%d' % (n, s, e)}


def names(files):
    return [f['file'].split('tmdb_id=')[1].split('&')[0] + (':%d' % f['episode'] if f['type'] == 'episode' else '')
            for f in files]


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


trakt = {'movie:1': {'t': NOW - 500, 'ids': [1]}, 'show:2': {'t': NOW - 100, 'ids': [2]}, 'movie:3': {'t': NOW - 900, 'ids': [3]}}
lists = [movie(1), movie(3), episode(2, 1, 4), episode(2, 1, 1)]
check('films and episodes in one row, last watched first, one card per show',
      names(w.merge(lists, trakt)), ['2:4', '1', '3'])
check('without dates: as Trakt gave them', names(w.merge(lists, None)), ['1', '3', '2:4'])

w.note('movie:9', movie(9), 700, 6000)
row = w.merge(lists, trakt)
check('a film left just now is first', names(row)[0], '9')
check('with where you left it', row[0]['resume'], {'position': 700, 'total': 6000})
check('and marked for the menu', row[0]['customproperties'], {'kp.watching': '1'})

w.note('movie:3', movie(3), 3000, 6000)
row = w.merge(lists, trakt)
check('known to Trakt too: once, with our newer place',
      (names(row)[:2], row[0]['resume']['position']), (['3', '9'], 3000))
check('played further on another device since: theirs',
      w.merge(lists, dict(trakt, **{'movie:3': {'t': NOW + 900, 'ids': [3]}}))[0]['resume']['position'], 100)

w.note('movie:9', movie(9), 5600, 6000)
check('watched to the end: gone', '9' in names(w.merge(lists + [movie(9)], dict(trakt, **{'movie:9': {'t': NOW - 5, 'ids': [9]}}))), False)

w.hide('show:2')
check('removed: gone, also from Trakt\'s list', names(w.merge(lists, trakt)), ['3', '1'])
check('removed, Trakt cannot say: still gone', '2:4' in names(w.merge(lists, None)), False)
later = dict(trakt, **{'show:2': {'t': time.time() + 60, 'ids': [2]}})
check('played again elsewhere: back', names(w.merge(lists, later))[0], '2:4')
w.note('show:2', episode(2, 1, 5), 300, 2400)
check('played again here: back, with the new episode', names(w.merge(lists, trakt))[0], '2:5')

data = w.load()
data['items']['movie:3'].update(t=NOW - 2 * 86400, seen=True)
w.save(data)
gone = {k: v for k, v in trakt.items() if k != 'movie:3'}
check('finished on another device: gone after a day', '3' in names(w.merge([movie(1)], gone)), False)
check('Trakt away: kept', '3' in names(w.merge([movie(1)], None)), True)
data['items']['movie:3']['seen'] = False
w.save(data)
check('never reached Trakt: kept', '3' in names(w.merge([movie(1)], gone)), True)
with open(w._file(), 'w') as fh:
    fh.write('{"items": ')
check('a broken file is an empty one', w.load(), {'items': {}, 'hidden': {}, 'done': {}, 'follow': {}})


# the next episodes in the same row (owner, 2026-12-28)
DAY = 86400


def nxt(n, s, e, days=None):
    return dict(episode(n, s, e), firstaired=time.strftime('%Y-%m-%d', time.localtime(NOW + days * DAY)) if days is not None else '')


def row(data=None, **more):
    return names(w.merge(lists, trakt, data or {'items': {}, 'hidden': {}, 'done': {}}, NOW, **more))


nexts = [nxt(2, 1, 5), nxt(5, 3, 2, -400), nxt(6, 1, 9, -900), nxt(7, 2, 1, 2)]
seen = {'show:2': NOW - 5000, 'show:5': NOW - 300, 'show:6': NOW - 30 * DAY, 'show:7': NOW - 60}
check('next episodes among the rest, by when you last watched', row(nexts=nexts, watched=seen), ['2:4', '5:2', '1', '3', '6:9'])
check('one card per show: in the middle of 4, not 5', '2:5' in row(nexts=nexts, watched=seen), False)
check('unless a later one was watched since', row(nexts=nexts, watched=dict(seen, **{'show:2': NOW + 60}))[0], '2:5')
check('not out yet: not here', [x for x in row(nexts=nexts, watched=seen) if x[0] == '7'], [])
check('a new episode of a show you follow comes forward', row(nexts=[nxt(6, 2, 1, -1)], watched={'show:6': NOW - 20 * DAY}),
      ['2:4', '1', '3', '6:1'])
check('before what you left longer ago', names(w.merge([movie(1)], {'movie:1': {'t': NOW - 5 * DAY, 'ids': [1]}},
      {'items': {}, 'hidden': {}, 'done': {}}, NOW, nexts=[nxt(6, 2, 1, -1)], watched={'show:6': NOW - 20 * DAY})), ['6:1', '1'])
check('Trakt cannot say when: after the rest, in its order', row(nexts=nexts), ['2:4', '1', '3', '5:2', '6:9'])
check('marked for the menu too', w.merge([], {}, {'items': {}, 'hidden': {}, 'done': {}}, NOW, nexts=nexts[1:2])[0]['customproperties'], {'kp.watching': '1'})

os.remove(w._file())
w.note('show:5', nxt(5, 3, 2), 2390, 2400)
check('just watched: that episode is gone at once', '5:2' in names(w.merge([], {}, nexts=nexts, watched=seen)), False)
check('and the one after it comes, first', names(w.merge([], {}, nexts=[nxt(5, 3, 3)] + nexts[2:], watched=seen))[0], '5:3')
w.redraw, w.forget_on_trakt = lambda *a: None, lambda *a: None
w.finish('show:6', 1, 9, None)
check('marked as watched: the same', names(w.merge([], {}, nexts=[nxt(6, 1, 9), nxt(6, 1, 10)], watched=seen)), ['6:10'])
w.remove('show:5', lambda *a: None)
check('removed by hand: the next one stays out too', names(w.merge([], {}, nexts=[nxt(5, 3, 3)], watched=seen)), [])
check('until you watch it again', names(w.merge([], {}, nexts=[nxt(5, 3, 4)], watched={'show:5': time.time() + 60})), ['5:4'])
with open(w._file(), 'w') as fh:
    fh.write('{"items": {}, "hidden": {"show:5": %d, "movie:1": 5}}' % NOW)
check('from before: what was watched does not hide what comes next', names(w.merge([], {}, nexts=[nxt(5, 3, 3)], watched={})), ['5:3'])

real = w.linked, w.watched_shows
w.linked, w.watched_shows = lambda: True, lambda: {}
from resources.lib import rows as r  # noqa: E402
r._trakt_answers = lambda: True
check('Trakt row failed once: keep what we have', w.fetch_next(lambda path: None, {})[0], None)
check('twice, while Trakt answers: nothing is left', w.fetch_next(lambda path: None, {'next_odd': True})[0], [])
w.linked, w.watched_shows = real

# the episode after this one comes at once, Trakt or not (owner, 2027-01-02)
from resources.lib import season as sn  # noqa: E402
SHELF = tempfile.mkdtemp()
r.folder = lambda: SHELF
w._known = lambda *a: None
os.remove(w._file())


def shelf(show, season, files):
    sn.keep(show, season, files)


shelf(8, 1, [nxt(8, 1, n, -30 + 7 * n) for n in range(1, 7)])      # 5 was out 5 days ago, 6 comes in 12
old = [nxt(8, 1, 2, -16)]                                          # what Trakt still says
w.note('show:8', nxt(8, 1, 2), 2390, 2400)
check('finished: the next one stands there at once', names(w.merge([], {}, nexts=old, watched={'show:8': NOW - 999})), ['8:3'])
check('also when Trakt knows nothing yet', names(w.merge([], {}, nexts=[], watched={})), ['8:3'])
check('never with a tick, also the next one', [f.get('playcount') for f in w.merge([], {}, nexts=[dict(nxt(8, 1, 4, -2), playcount=2)], watched={})], [0])
check('Trakt is further: its own', names(w.merge([], {}, nexts=[nxt(8, 1, 4, -2)], watched={})), ['8:4'])
check('all seen on another device: gone', names(w.merge([], {}, nexts=[], watched={'show:8': time.time() + 5000})), [])
check('Trakt still has where you were, a little later: stays out',
      names(w.merge([episode(8, 1, 2)], {'show:8': {'t': time.time() + 20, 'ids': [1]}}, nexts=[], watched={})), ['8:3'])
w.note('show:8', nxt(8, 1, 3), 300, 2400)
check('in the middle of the next: where you are', [(f['episode'], f['resume']['position']) for f in w.merge([], {}, nexts=old)], [(3, 300)])
check('and without a tick', w.merge([dict(episode(8, 1, 3), playcount=1)], {})[0].get('playcount'), 0)
w.note('show:8', nxt(8, 1, 3), 2050, 2400)
check('85 percent: not over', names(w.merge([], {}, nexts=[], watched={})), ['8:3'])
check('unless Trakt calls it watched', names(w.merge([], {}, nexts=[nxt(8, 1, 4, -2)], watched={'show:8': time.time()})), ['8:4'])
check('the credits roll at 85 percent: over', w.note('show:8', nxt(8, 1, 3), 2050, 2400, 2040), True)
check('so the next one', names(w.merge([], {}, nexts=[], watched={})), ['8:4'])
w.note('show:8', nxt(8, 1, 5), 2400, 2400)
check('the next is not out yet: nothing', names(w.merge([], {}, nexts=[], watched={})), [])
sn.fetch = lambda show, season: [nxt(8, 2, 1, -3)] if season == 2 else None
shelf(8, 1, [nxt(8, 1, 1, -30), nxt(8, 1, 2, -20)])
w.redraw = lambda *a: None
w.note('show:8', nxt(8, 1, 2), 2400, 2400)
for _ in range(50):
    if w.load()['follow']:
        break
    time.sleep(.05)
check('the last one of its season: the next season', names(w.merge([], {}, nexts=[], watched={}))[0].split(':')[1] + str(w.load()['follow']['show:8']['season']), '12')
w.hide('show:8')
check('removed by hand: nothing follows', (names(w.merge([], {}, nexts=[], watched={})), w.load()['follow']), ([], {}))
w.note('movie:4', movie(4), 5900, 6000)
check('a film to the end: gone, also when Trakt is a little later',
      names(w.merge([movie(4)], {'movie:4': {'t': time.time() + 30, 'ids': [4]}})), [])

# the row under the player's controls
asked = []
sn.fetch = lambda show, season: asked.append((show, season)) or [dict(nxt(int(show), season, n, -9 * n), title='T%d' % n) for n in (1, 2, 3)]
sn.xbmc.Monitor = lambda: type('M', (), {'waitForAbort': lambda self, s=0: False})()
home = sn.xbmcgui.Window(10000)
sn.begin('12', 1, 2, lambda *a: None).join()
check('asked once, drawn, standing at the one that plays',
      (asked, home.getProperty('KP.Season.At'), home.getProperty('KP.Season.Show'), len(r.prepared(sn.ROW)['records'])), ([('12', 1)], '1', '12.1', 3))
check('the next episode: no question', (sn.begin('12', 1, 3, lambda *a: None), home.getProperty('KP.Season.At')), (None, '2'))
sn.clear()
check('another show: not these', (home.getProperty('KP.Season.Show'), r.prepared(sn.ROW)), ('', None))
print('all fine')
