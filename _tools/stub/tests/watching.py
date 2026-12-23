"""Continue Watching: what is in the row, in which order, and what stays out
(resources/lib/watching.py). Run: python3 _tools/stub/tests/watching.py"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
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
check('a broken file is an empty one', w.load(), {'items': {}, 'hidden': {}})
