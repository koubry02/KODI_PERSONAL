"""Who's that: the faces of what plays, and what of yours you know them from (resources/lib/people.py)."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import types
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup'))
from resources.lib import people, rows  # noqa: E402

asked = []
def person(n, role='', art='http://image.tmdb.org/t/p/w500/x%d.jpg'):
    return {'title': 'P%d' % n, 'uniqueid': {'tmdb': str(n)}, 'customproperties': {'character': role}, 'art': {'thumb': art % n if art else ''}}
def directory(path):
    asked.append(path)
    if 'info=cast' in path:
        if 'episode=' in path: return [] if 'tmdb_id=2' in path else [person(1, 'Nora / Old Nora'), person(1, 'Again'), person(7, 'Guest'), {'title': 'nobody'}]
        return [person(3)] if 'tmdb_id=2' in path else []
    if 'stars_in_both' in path:
        return [{'type': 'movie', 'title': 'A', 'uniqueid': {'tmdb': '50'}, 'file': 'plugin://x/?tmdb_type=movie&tmdb_id=50', 'votes': '1,200'}]
rows._directory = directory
def t(n, votes, genres=('drama',)): return {'title': 'T%d' % n, 'year': 2000, 'ids': {'tmdb': n, 'imdb': 'tt%07d' % n}, 'votes': votes, 'genres': list(genres)}
class Brain(object):
    data = {'watched': [{'key': 'movie:10', 'w': .4, 't': 'T10'}, {'key': 'movie:11', 'w': 1.2, 't': 'T11'}, {'key': 'show:12', 'w': -.3, 't': 'T12'}, {'key': 'movie:13', 'w': .5, 'want': 1}]}
    on, down = True, False
    def linked(self): return self.on
    def learn(self): pass
    def ask(self, path):
        asked.append(path)
        if self.down: return []
        if path.startswith('search/'): return [{'person': {'ids': {'trakt': 9}}}]
        if path.startswith('people/9/movies'): return {'cast': [{'characters': ['X'], 'movie': t(10, 5)}, {'characters': ['X'], 'movie': t(11, 3)}, {'characters': ['X'], 'movie': t(13, 9)},
                                                                {'characters': ['Himself'], 'movie': t(14, 99)}, {'characters': [], 'movie': t(15, 50)}, {'character': 'Y', 'movie': {'title': 'no number', 'ids': {}}}]}
        return {'cast': [{'characters': ['X'], 'show': t(12, 7)}, {'characters': ['X'], 'show': t(16, 80, ['talk-show'])}]}
    @staticmethod
    def _together(works): [w() for w in works]
brain = Brain()
log = lambda *a: print(*a)
who = people.People(lambda: brain, log)

got = who.cast('show', '1', '2', '3')
assert got == [{'id': '1', 'n': 'P1', 'r': 'Nora', 'p': 'https://image.tmdb.org/t/p/w185/x1.jpg'}, {'id': '7', 'n': 'P7', 'r': 'Guest', 'p': 'https://image.tmdb.org/t/p/w185/x7.jpg'}], got
n = len(asked); assert who.cast('show', '1', '2', '3') is got and len(asked) == n          # asked once
assert [p['n'] for p in who.cast('show', '2', '1', '1')] == ['P3']                         # nothing for the episode: the series
assert who.cast('movie', '9') == []                                                        # nobody: no fault, and asked again next time
assert who.known_from(['1'], 'movie:11') == {'1': ['T10', 'T12']}                          # not what plays now, nor what is only wanted
assert who.known_from(['1']) == {'1': ['T11', 'T10']}
mine, rest = who.page('1')
assert [x['t'] for x in mine] == ['T11', 'T10', 'T12'] and [x['t'] for x in rest] == ['T15', 'T13'], (mine, rest)
assert mine[0]['p'].endswith('tt0000011/img') and mine[2]['k'] == 'show'
brain.on = False; who = people.People(lambda: brain, log)
mine, rest = who.page('5'); assert not mine and rest[0]['id'] == '50', rest                # without Trakt
brain.on, brain.down = True, True; who = people.People(lambda: brain, log)
assert who.page('5')[1][0]['id'] == '50'                                                   # Trakt is down
rows._directory = lambda path: None
who = people.People(lambda: brain, log); assert who.page('5') == ([], []) and who.known_from(['5']) == {} and who.cast('movie', '1') == []
# A shared page: only the places we know, and never something at home.
from resources.lib import phone  # noqa: E402
import urllib.request  # noqa: E402
opened = []
class Page(object):
    def __init__(self, text): self.text = text
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def read(self, n): return self.text.encode()
def get(request, timeout=0):
    opened.append(request.full_url)
    if 'oembed' in request.full_url: return Page('{"title": "Slow Thunder | Official Trailer"}')
    if 'gone' in request.full_url: raise OSError('no')
    return Page('<head><meta property="og:title" content="Salt &amp; Road"/><title>x</title>')
urllib.request.urlopen = get
for bad in ('http://youtu.be/x', 'https://192.168.1.1/', 'https://youtu.be@evil.test/x', 'https://notyoutube.com/', 'https://youtube.com.evil.test/', 'https://youtu.be:8080/', 'file:///etc/passwd', '', None, 'https://['):
    try: assert phone.title_of(bad, log) == '', bad
    except ValueError: raise AssertionError(bad)
assert not opened
assert phone.title_of('https://youtu.be/abc', log) == 'Slow Thunder | Official Trailer'
assert phone.title_of('https://boxd.it/abc', log) == 'Salt & Road' and phone.title_of('https://boxd.it/gone', log) == ''
print('ok')
