"""New episodes for the phones: which, when, and what is said (resources/lib/news.py).
Run: python3 _tools/stub/tests/news.py"""
import os
import sys
import tempfile
import time

os.environ['TZ'] = 'Africa/Casablanca'
time.tzset()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
from resources.lib import kstate, news, phone, quicksearch, rows  # noqa: E402


def check(what, got, want=True):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


NOW = time.mktime((2026, 12, 28, 20, 0, 0, 0, 0, -1))


def utc(days, hh, mm=0):
    return time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime(NOW - NOW % 86400 + days * 86400 + hh * 3600 + mm * 60))


def ep(s, e, when, name=''):
    return {'season': s, 'episode': e, 'released': when, 'name': name or 'E%d' % e}


clock = lambda n: time.strftime('%d %H:%M', time.localtime(n['at']))        # noqa: E731
show = {'k': 'show', 'id': '9', 'im': 'tt9', 't': 'Salt Road', 'p': 'https://x/p.jpg', 'w': 'no'}
got = news.notes(show, [ep(2, 4, utc(-3, 20)), ep(2, 5, utc(1, 20), 'The Lighthouse'), ep(2, 6, utc(8, 2)), ep(2, 7, utc(15, 22, 30)),
                        ep(0, 1, utc(1, 20)), ep(2, 9, utc(60, 20)), ep(2, 8, ''), ep(2, 10, 'soon')], NOW)
check('only what is coming, no extras, nothing without a date', [(n['s'], n['e']) for n in got], [(2, 5), (2, 6), (2, 7)])
check('an hour after, or in the morning', [clock(n) for n in got], ['29 21:00', '05 09:00', '13 09:00'])
check('what the phone gets', {k: v for k, v in got[0].items() if k != 'at'},
      {'k': 'show', 'id': '9', 'im': 'tt9', 't': 'Salt Road', 'p': 'https://x/p.jpg', 's': 2, 'e': 5, 'et': 'The Lighthouse', 'n': 1})
got = news.notes(show, [ep(3, e, utc(4, 8)) for e in (3, 1, 2)], NOW)
check('a season at once: one note', [(n['s'], n['e'], n['n']) for n in got], [(3, 1, 3)])
check('watched already: nothing', news.notes(show, [ep(2, 5, utc(1, 20))], NOW, (2, 5)), [])

FOLDER = tempfile.mkdtemp()
rows.folder = lambda: FOLDER + '/'
kstate.has_video = lambda: False


def row(n, imdb='', s=None, e=None):
    f = {'type': 'episode' if s else 'tvshow', 'title': 'x', 'showtitle': 'Show %d' % n, 'file': 'plugin://x/?tmdb_type=tv&tmdb_id=%d' % n,
         'uniqueid': {'tvshow.imdb' if s else 'imdb': imdb} if imdb else {}}
    return dict(f, title='Show %d' % n, season=s or 0, episode=e or 0)


rows.save('for-you-watchlist', {'files': [row(1, 'tt1'), {'type': 'movie', 'title': 'M', 'file': 'plugin://x/?tmdb_type=movie&tmdb_id=5'}, row(2)]})
rows.save('for-you-continue-watching', {'files': [row(1, 'tt1', 1, 3), row(3, 'tt3', 2, 2)]})
asked = []


class Catalogue(object):
    away = False

    def __init__(self):
        self.answers = {}

    def search(self, kind, text):
        return [{'imdb_id': 'tt77'}, {'imdb_id': 'tt2'}]

    def details(self, kind, imdb):
        asked.append(imdb)
        if Catalogue.away:
            raise OSError('away')
        later = time.strftime('%Y-%m-%dT12:00:00Z', time.gmtime(time.time() + 3 * 86400))
        return {'moviedb_id': imdb[2:], 'videos': [ep(1, 3, later), ep(1, 9, later)] if imdb == 'tt1' else [ep(5, 1, later)]}


quicksearch.Catalogue = Catalogue
log = lambda text, level=0: None                                            # noqa: E731
n = news.News(os.path.join(FOLDER, 'news.json'), phone.short, log)
check('the first time: look', n.due())
check('something to say', n.look(lambda s: False))
check('one per show, never at the same moment', (len(n.notes), len({x['at'] for x in n.notes})), (3, 3))
check('a show without that number is found by its name', n.shows['show:2'], 'tt2')
check('not again at once', n.due(), False)
check('nothing new', n.look(lambda s: False), False)
again = news.News(os.path.join(FOLDER, 'news.json'), phone.short, log)
check('kept', (again.notes, again.shows, again.due()), (n.notes, n.shows, False))
again.at -= 120
rows.save('watchlist-series', {'files': [row(8, 'tt8')]})
check('a show was added: look', again.due())
Catalogue.away = True
before = list(again.notes)
again.look(lambda s: False)
check('no internet: what we knew stays', again.notes, before)
check('Kodi closes: stop', again.look(lambda s: True), False)
kstate.has_video = lambda: True
check('never during a film', again.due(), False)
print('all fine')
