"""A TV made of paper: the real resources/lib/phone.py with a pretend Kodi, for
trying the app against a local relay.
  npx wrangler dev -c phone/relay/wrangler.jsonc --port 8787
  python3 phone/test/faketv.py http://localhost:8787 /tmp/faketv      (writes link.txt there)
Commands on its input: "news 20" (a new episode in 20 seconds), "pair", "unlink", "drop" (line cut), "add" (a title from Trakt), "quit"."""
import json, os, sys, time, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..', '_tools', 'stub'), os.path.join(HERE, '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
import xbmc, xbmcgui, xbmcvfs  # noqa: E401,E402
from resources.lib import files, hearts, history, news, kstate, phone, quicksearch, rows, watching  # noqa: E402

RELAY, HOME = sys.argv[1], sys.argv[2]
ART = os.environ.get('LUNE_ART') or 'https://img.test/'        # drawn posters: phone/test/iphone/pretend.py
os.makedirs(HOME + '/rows', exist_ok=True)
phone._path = lambda name: os.path.join(HOME, name)
phone.address = lambda: RELAY
if os.environ.get('LUNE_ART'):
    phone._picture = lambda art, *names: next((art[n] for n in names if art.get(n)), '')
rows.folder = lambda: HOME + '/rows/'
hearts._file = lambda: HOME + '/hearts.json'
watching.linked = lambda: False
watching._file = lambda: HOME + '/watching.json'
watching.forget_on_trakt = lambda key: 0
history._file = lambda: HOME + '/history.json'
def trakt(path, *_more):          # season 1 of everything was watched, no film
    if path.startswith('search/'): kind = path.split('type=')[1]; return [{'type': kind, kind: {'ids': {'trakt': 1}}}]
    if path.startswith('shows/'): return {'seasons': [{'number': 1, 'episodes': [{'number': n, 'completed': n < 5} for n in range(1, 9)]}]}
    return []
def seen(*what, real=history.seen):
    watching.linked, watching._ask = lambda: True, trakt
    try: return real(*what)
    finally: watching.linked = lambda: False
history.seen = seen
rows.prepare = lambda *a: None
xbmcvfs.translatePath = lambda p: HOME if 'addon_data' in p else p
LOG = open(HOME + '/log.txt', 'a', buffering=1)
def log(text, level=0): LOG.write('%.2f %s\n' % (time.time(), text))
log.__name__ = 'log'
quicksearch.CATALOGUE.details = lambda kind, imdb: {'name': 'From the catalogue', 'moviedb_id': int(imdb[2:]), 'poster': 'https://img.test/%s.jpg' % imdb, 'imdb_id': imdb}

from resources.lib import match  # noqa: E402
if os.environ.get('LUNE_ART'):
    match.ART = ART + '{}{}.svg'
MORE = ['Slow Thunder', 'Low Tide', 'Glass Coast', 'A House of Wind', 'Ember Valley', 'North by Night', 'Salt Road', 'The Quiet Engine', 'Paper Suns', 'Night Ferry', 'Harbour Nine', 'The Far Orchard', 'Tin Moon', 'A Map of Rain', 'The Last Lantern', 'Copper Sky']
KINDS = [['thriller', 'mystery'], ['drama', 'romance'], ['science-fiction', 'adventure'], ['comedy', 'family'], ['crime', 'drama'], ['fantasy', 'adventure']]
def film(n): return {'title': MORE[n % 16] + ('' if n < 316 else ' ' + str(n // 16 - 17)), 'year': 1998 + n % 27, 'ids': {'tmdb': n, 'imdb': 'tt%07d' % n, 'trakt': n}, 'genres': KINDS[n % 6], 'rating': 7.1 + n % 17 / 10, 'votes': 9000, 'language': 'en', 'runtime': 84 + n * 7 % 70, 'released': '2015-01-01',
                     'overview': 'A mapmaker comes home to a town the sea is slowly taking back, and finds her own handwriting on every map. The harbour keeps its lights on for ships nobody has seen in years.'}
def table(_self, path):
    time.sleep(.15)
    if path.startswith('sync/watched/'): return [{'plays': 9, 'last_watched_at': '2026-12-20T00:00:00Z', path.split('/')[2][:5].rstrip('s?'): film(300 + i)} for i in range(12)]
    if path.endswith('type=person'): return [{'type': 'person', 'person': {'ids': {'trakt': int(path.split('/')[2].split('?')[0])}}}]
    if path.startswith('people/'):
        n, kind = int(path.split('/')[1]), path.split('/')[2][:5].rstrip('s?')
        return {'cast': [{'characters': ['Self' if i == 3 else 'Mara'], kind: film(300 + (n * 5 + i * 7) % 90 + (n == 904) * 40)} for i in range(9 if n != 905 else 0)]}
    if '/related' in path: n = int(''.join(c for c in path.split('/')[1] if c.isdigit())); return [film(316 + (n * 31 + i * 7) % 160) for i in range(14)]
    return []
match._file = lambda: HOME + '/match.json'
match.Brain.linked, match.Brain.ask = staticmethod(lambda: True), table

from resources.lib import people  # noqa: E402
CAST = [('Ada Lind', 'Nora'), ('Teo Marsh', 'Captain Hale'), ('Ines Okoro', 'Dr. Vale'), ('Jon Aster', 'The Ferryman'), ('Mila Ferrant-Dubois', 'Young Nora'), ('Oskar Bell', 'Sam'), ('Rui Tavares', 'Harbour master'), ('Pia North', '')]
def folder_of(path, real=rows._directory):
    if 'info=cast' in path:
        time.sleep(.4)
        return [{'title': n, 'label': n, 'uniqueid': {'tmdb': str(901 + i)}, 'customproperties': {'character': r, 'tmdb_id': str(901 + i)}, 'art': {'thumb': ART + 'f%d.svg' % i if i != 3 else ''}} for i, (n, r) in enumerate(CAST)]
    return real(path)
rows._directory = folder_of
if os.environ.get('LUNE_ART'):
    people.face = lambda url: url

NAMES = ['Slow Thunder', 'Low Tide', 'Glass Coast', 'A House of Wind', 'Ember Valley', 'North by Night', 'Salt Road', 'The Quiet Engine', 'Paper Suns', 'Night Ferry', 'Harbour Nine', 'The Far Orchard']
def show(i, s=None, e=None, pc=0, date=''):
    f = {'type': 'episode' if s else 'tvshow', 'title': ['Homecoming', 'The Long Way Round', 'Salt', 'What the River Said'][i % 4] if s else NAMES[i], 'showtitle': NAMES[i], 'year': 2026,
         'file': 'plugin://x/?info=play&tmdb_type=tv&tmdb_id=%d' % (100 + i), 'uniqueid': {'tvshow.tmdb': str(100 + i)}, 'customproperties': {'tvshow.imdb_id': 'tt%07d' % (100 + i)} if s else {'imdb_id': 'tt%07d' % (100 + i)},
         'art': {'tvshow.poster': (ART + 'p%d.svg') % i, 'poster': (ART + 'p%d.svg') % i, 'landscape': (ART + 'w%d.svg') % i, 'thumb': (ART + 'w%d.svg') % i}, 'firstaired': date}
    if s: f.update(season=s, episode=e)
    if pc: f['resume'] = {'position': pc, 'total': 100}
    return f
def movie(i):
    return {'type': 'movie', 'title': NAMES[i], 'year': 2025, 'file': 'plugin://x/?info=play&tmdb_type=movie&tmdb_id=%d' % (200 + i), 'uniqueid': {'tmdb': str(200 + i), 'imdb': 'tt%07d' % (200 + i)},
            'art': {'poster': (ART + 'p%d.svg') % i, 'fanart': (ART + 'w%d.svg') % i}}
day = lambda n: time.strftime('%Y-%m-%d', time.localtime(time.time() + n * 86400))
for name, got in {'for-you-continue-watching': [show(0, 2, 1, 38), show(1, 1, 5, 71), show(2, 1, 4), show(3, 2, 2), show(6, 1, 1)], 'for-you-this-week': [show(2, 2, 1, 0, day(0)), show(4, 1, 7, 0, day(1)), show(5, 3, 2, 0, day(3))],
                  'for-you-watchlist': [show(3), movie(4), show(5)], 'watchlist-series': [show(3), show(5)], 'watchlist-movies': [movie(4)], 'for-you-recently-watched': [show(6, 1, 4), movie(8), show(7, 2, 3)], 'series-trending': [show(i) for i in range(11, 1, -1)], 'movies-trending': [movie(i) for i in range(2, 12)]}.items():
    if not os.path.exists(HOME + '/rows/' + name + '.json'): rows.save(name, {'time': 0, 'files': got})

P = {'on': 1, 'at': 1182.0, 'of': 3120, 'since': time.time(), 'up': True, 'sub': 0, 'aud': 0}
DONE = []
now = lambda: P['at'] + (time.time() - P['since'] if P['on'] else 0)
def put(at=None, on=None): P.update(at=now() if at is None else at, since=time.time(), on=P['on'] if on is None else on)
class Player(object):
    def getPlayingFile(self): return 'x' if P['up'] else 1 / 0
    def getTotalTime(self): return P['of']
    def getTime(self): return now()
    def seekTime(self, t): put(t); DONE.append('seek %d' % t)
    def stop(self): P['up'] = False; DONE.append('stop')
xbmc.Player = Player
kstate.has_video = kstate.has_media = lambda: P['up']
kstate.live_tv = lambda: False
kstate.fullscreen_video = lambda: P['up']
kstate.dialog_open = lambda: False
kstate.window = lambda: 10000
xbmcgui.getCurrentWindowDialogId = lambda: 10103 if os.path.exists(HOME + '/keyboard') else 9999
label = {'VideoPlayer.TVShowTitle': 'Slow Thunder', 'VideoPlayer.Title': 'Homecoming', 'VideoPlayer.Season': '2', 'VideoPlayer.Episode': '1', 'Player.Art(tvshow.landscape)': ART + 'w0.svg', 'Player.Art(tvshow.poster)': ART + 'p0.svg'}
xbmc.getInfoLabel = lambda n: label.get(n, '')
split = lambda s: {'hours': int(s // 3600), 'minutes': int(s % 3600 // 60), 'seconds': int(s % 60)}
subs = [{'index': i, 'language': l, 'name': ''} for i, l in enumerate(('eng', 'fre', 'ara'))]
def rpc(method, **p):
    if method == 'Player.GetProperties':
        return {'time': split(now()), 'totaltime': split(P['of']), 'speed': P['on'], 'subtitles': subs, 'currentsubtitle': subs[max(0, P['sub'])], 'subtitleenabled': P['sub'] >= 0,
                'audiostreams': [{'index': 0, 'language': 'eng', 'codec': 'eac3', 'channels': 6}, {'index': 1, 'language': 'fre', 'codec': 'ac3', 'channels': 6}], 'currentaudiostream': {'index': P['aud']}}
    DONE.append(method + ' ' + json.dumps(p))
    if method == 'Player.PlayPause': put(on=1 if p['play'] else 0)
    if method == 'Player.SetSubtitle': P['sub'] = p['subtitle'] if p['subtitle'] != 'off' else -1
    if method == 'Player.SetAudioStream': P['aud'] = p['stream']
phone._rpc = rpc
xbmc.ENGLISH_NAME = 2
xbmc.convertLanguage = lambda c, f: {'eng': 'English', 'fre': 'French', 'ara': 'Arabic'}.get(c, '')
from resources.lib import player_menu  # noqa: E402
from resources.lib import hints  # noqa: E402
hints.for_phones = lambda skip='': ({'a': 'Controls', 'b': 'Stop', 'x': 'Subtitles', 'y': skip or 'Info', 'view': 'Home', 'menu': 'More'} if P['up'] else
                                   {'a': 'Open', 'b': 'Top', 'x': 'Remove from Watchlist', 'y': 'Search', 'view': 'Home', 'menu': 'Options'})
player_menu.PlayerMenu._rpc = staticmethod(rpc)
def builtin(text, wait=False):
    DONE.append(text)
    if text.startswith('PlayMedia'): P['up'] = True; put(0, 1)
xbmc.executebuiltin = builtin
class Monitor(object):
    def abortRequested(self): return False
    def waitForAbort(self, t=0): time.sleep(min(t, 0.5)); return False
xbmc.Monitor = Monitor
xbmc.sleep = lambda ms: time.sleep(ms / 1000.0)
xbmcgui.Window(10000).setProperty('script.trakt.ids', '{"tmdb": 100, "imdb": "tt0000100"}'); xbmcgui.Window(10000).setProperty('kodipersonal.skip', 'x|200'); xbmcgui.Window(10000).setProperty('kodipersonal.skip_label', 'Skip Intro')

news.News.due = lambda self: False
def coming(seconds):
    at = int(time.time()) + seconds
    phones.news.notes = [{'k': 'show', 'id': '106', 'im': 'tt0000106', 't': 'Salt Road', 'p': ART + 'p6.svg', 'at': at + i, 's': 2, 'e': 5 + i, 'et': 'The Lighthouse', 'n': 1} for i in range(2)]
    phones.news.at = time.time()
phones = phone.Phones(log)
phones.start()
def tell():
    while True:
        with open(HOME + '/did.json.tmp', 'w') as fh: json.dump({'did': DONE, 'phones': [p['name'] for p in phones.data['phones'].values()], 'here': len(phones.sessions), 'line': bool(phones.line)}, fh)
        os.replace(HOME + '/did.json.tmp', HOME + '/did.json')
        time.sleep(0.05)
import threading  # noqa: E402
threading.Thread(target=tell, daemon=True).start()
for command in iter(sys.stdin.readline, ''):
    command = command.strip()
    if command == 'pair':
        with open(HOME + '/link.txt', 'w') as fh: fh.write(phones.invite())
    elif command.startswith('news'): coming(int(command.split()[1]))
    elif command == 'uninvite': phones.uninvite()
    elif command == 'unlink': phones.unlink(sorted(phones.data['phones'])[0])
    elif command == 'drop' and phones.line: phones.line.sock.close()
    elif command == 'nothing': P['up'] = False
    elif command == 'add':
        entry = rows.load('for-you-watchlist'); entry['files'].append(movie(9)); rows.save('for-you-watchlist', entry)
    elif command == 'quit': os._exit(0)
while True: time.sleep(60)
