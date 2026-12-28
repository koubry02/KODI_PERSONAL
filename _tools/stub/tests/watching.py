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
check('a broken file is an empty one', w.load(), {'items': {}, 'hidden': {}, 'done': {}})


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
print('all fine')
