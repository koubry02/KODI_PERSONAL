"""What was watched, the same on the TV, the phones and Trakt (resources/lib/history.py).
Run: python3 _tools/stub/tests/history.py"""
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
from resources.lib import history, phone, rows, watching  # noqa: E402

FOLDER = tempfile.mkdtemp()
history._file = lambda: os.path.join(FOLDER, 'history.json')
watching._file = lambda: os.path.join(FOLDER, 'watching.json')
rows.folder = lambda: FOLDER
rows.prepare = lambda *a, **k: None
history.threading = types.SimpleNamespace(Thread=lambda target, args, **k: types.SimpleNamespace(start=lambda: target(*args)))
watching.threading = types.SimpleNamespace(Thread=lambda **k: types.SimpleNamespace(start=lambda: None))
quiet = lambda *a: None         # noqa: E731


def check(what, got, want=True):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def names():
    return [f['title'] for f in (rows.load(history.ROW) or {}).get('files', [])]


told, trakt = [], [True]


def tell(path, body):
    if not trakt[0]:
        raise OSError('away')
    told.append((path, body))


watching.linked, watching.tell = lambda: True, tell

# A phone marks an episode while Trakt is away.
trakt[0] = False
at = int(time.time())
check('taken', phone.watched({'c': 'watched', 'on': 1, 'k': 'show', 'id': '9', 'im': 'tt0009', 's': 2, 'e': 3, 't': 'Low Tide',
                              'et': 'The Rope', 'p': 'https://x/p.jpg', 'w': 'https://x/w.jpg'}, quiet), (True, 'Low Tide'))
check('in the row at once', names(), ['The Rope'])
f = rows.load(history.ROW)['files'][0]
back = phone.short(f)
check('the phones read it back', {k: back[k] for k in ('k', 'id', 't', 's', 'e', 'et', 'p', 'w')},
      {'k': 'show', 'id': '9', 't': 'Low Tide', 's': 2, 'e': 3, 'et': 'The Rope', 'p': 'https://x/p.jpg', 'w': 'https://x/w.jpg'})
check('it goes to every phone', [x['t'] for x in phone.lists()['history']], ['Low Tide'])
check('Trakt has not heard', (told, history.tell(quiet)), ([], False))
check('and Trakt\'s own list does not take it away', [x['title'] for x in history.lay([{'title': 'Old', 'type': 'movie', 'file': 'x?tmdb_type=movie&tmdb_id=1'}])],
      ['The Rope', 'Old'])
trakt[0] = True
check('told when it is back', (history.tell(quiet), len(told)), (True, 1))
path, body = told[0]
part = body['shows'][0]
check('what Trakt gets', (path, part['ids'], part['seasons'][0]['number'], part['seasons'][0]['episodes'][0]['number']),
      ('sync/history', {'tmdb': 9, 'imdb': 'tt0009'}, 2, 3))
check('with the time it was marked, not told', part['seasons'][0]['episodes'][0]['watched_at'][:16],
      time.strftime('%Y-%m-%dT%H:%M', time.gmtime(at)))
check('only once', (history.tell(quiet), len(told)), (True, 1))
check('a late list from Trakt does not take it away either', len(history.lay([])), 1)
data = history.waiting()
data[0]['told'] -= 2000
history._save(data)
check('later Trakt alone counts', (history.waiting(), history.lay([])), ([], []))

# Not watched after all.
phone.watched({'on': 0, 'k': 'show', 'id': '9', 's': 2, 'e': 3, 't': 'Low Tide'}, quiet)
check('gone from the row, and on Trakt', (names(), told[-1][0], 'watched_at' in str(told[-1][1])), ([], 'sync/history/remove', False))

# A film; and nonsense.
phone.watched({'on': 1, 'k': 'movie', 'id': '5', 't': 'Copper Sky', 'y': 2021}, quiet)
check('a film', (names(), told[-1][1]['movies'][0]['ids']), (['Copper Sky'], {'tmdb': 5}))
count = len(told)
for bad in ({}, {'k': 'show', 'id': '9', 'on': 1}, {'k': 'movie', 'id': 'x', 'on': 1}, {'k': 'show', 'id': '9', 's': 'a', 'e': 1, 'on': 1}):
    check('refused {}'.format(bad), (phone.watched(bad, quiet), len(told)), ((True, ''), count))

# Continue Watching: another episode going on stays there.
now = {'type': 'episode', 'title': 'Now', 'season': 3, 'episode': 4, 'file': 'x?tmdb_type=tv&tmdb_id=9', 'customproperties': {'tmdb_type': 'tv', 'tmdb_id': '9'}}
rows.save(watching.ROW, {'time': 0, 'reload': '', 'source': [], 'trakt': None, 'files': [now]})
watching.note('show:9', now, 100, 1000)
history.mark(True, 'show:9', 1, 1, quiet, lambda: history.plain('show:9', 'Low Tide', 1, 1, 'First'))
check('an old episode marked: the place in the new one stays', 'show:9' in watching.load()['items'])
history.mark(True, 'show:9', 3, 4, quiet, lambda: now)
check('the one going on marked: out', 'show:9' in watching.load()['items'], False)

# Watched to the end on the TV: there at once, said to Trakt by the player.
count = len(told)
watching.note('movie:77', {'type': 'movie', 'title': 'Salt', 'file': 'x?tmdb_type=movie&tmdb_id=77', '_same': True}, 990, 1000)
check('a film that ended', (names()[0], len(told), history.tell(quiet), len(told)), ('Salt', count, True, count))

# What was watched of a title.
answers = {'search/imdb/tt0009?type=show': [{'type': 'show', 'show': {'ids': {'trakt': 12}}}],
           'shows/12/progress/watched?hidden=false&specials=false': {'seasons': [
               {'number': 1, 'episodes': [{'number': 1, 'completed': True}, {'number': 2, 'completed': False}]}, {'number': 2, 'episodes': []}]},
           'search/tmdb/5?type=movie': [{'type': 'movie', 'movie': {'ids': {'trakt': 13}}}], 'sync/history/movies/13?limit=1': []}
watching._ask = lambda path, *a: answers[path]
check('episodes, with ours over it', history.seen('show', '9', 'tt0009'), {'1': [1], '3': [4]})
check('a film just marked', history.seen('movie', '5'), 1)
check('one Trakt does not know', history.seen('movie', '6'), None)
watching.linked = lambda: False
check('no Trakt', history.seen('show', '9'), None)

# The whole Watchlist, not only the first page.
one = lambda n: {'type': 'tvshow', 'title': 'S%d' % n, 'file': 'x?tmdb_type=tv&tmdb_id=%d' % n}     # noqa: E731
pages = {2: [one(n) for n in range(20, 40)], 3: [one(39), one(40)]}
rows._directory = lambda path: pages.get(int(path.rpartition('=')[2]))
check('all pages, each title once', [len(rows._all_pages('p?x=1', [one(n) for n in range(20)])), len(rows._all_pages('p?x=1', [one(1)]))], [41, 1])
print('all fine')
