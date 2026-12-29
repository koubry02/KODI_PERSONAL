"""Lune, the TV's side: the QR code, the sealed line, the shared Watchlist and
what a phone may ask (resources/lib/phone.py, hearts.py, qr.py, phoneseal.py).
Run: python3 _tools/stub/tests/phone.py. The whole line: phone/test/line.py."""
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
import xbmc  # noqa: E402
from resources.lib import hearts, kstate, phone, phoneseal, qr, watching  # noqa: E402

FOLDER = tempfile.mkdtemp()
hearts._file = lambda: os.path.join(FOLDER, 'hearts.json')
phone._path = lambda name: os.path.join(FOLDER, name)


def check(what, got, want=True):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


# the code on the TV
try:
    import qrcode
    from qrcode.util import MODE_8BIT_BYTE, QRData
    for text in ('a', 'https://tv.koubry.eu.org/#p=' + 'aZ-9_' * 15, 'x' * 150, 'y' * 210):
        grid = qr.matrix(text)
        same = False
        for mask in range(8):
            q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0, mask_pattern=mask)
            q.add_data(QRData(text, mode=MODE_8BIT_BYTE))
            q.make(fit=True)
            same = same or [[bool(c) for c in row] for row in q.modules] == [[bool(c) for c in row] for row in grid]
        check('QR code of {} letters is what the qrcode library draws'.format(len(text)), same)
except ImportError:
    print('--   no qrcode library here: its comparison is skipped')
check('a picture', qr.png('abc', 60, 90)[:8], b'\x89PNG\r\n\x1a\n')

# the line
keys, other = phoneseal.Keys(os.urandom(32)), phoneseal.Keys(os.urandom(32))
line = phoneseal.seal(keys, 'up:a:b', 3, {'c': 'pause', 't': 'é 月'})
check('opened', phoneseal.open_(keys, 'up:a:b', line), (3, {'c': 'pause', 't': 'é 月'}))
check('not for another moment', phoneseal.open_(keys, 'up:a:c', line), None)
check('not with another number', phoneseal.open_(keys, 'up:a:b', '4' + line[1:]), None)
check('not with another key', phoneseal.open_(other, 'up:a:b', line), None)
check('nonsense', [phoneseal.open_(keys, 'x', t) for t in ('', '1.', 'x.y', '1.AAAA', None)], [None] * 5)


# the Watchlist
def show(n):
    return {'type': 'tvshow', 'title': 'S%d' % n, 'file': 'plugin://x/?info=details&tmdb_type=tv&tmdb_id=%d' % n}


def movie(n):
    return {'type': 'movie', 'title': 'M%d' % n, 'file': 'plugin://x/?info=play&tmdb_type=movie&tmdb_id=%d' % n}


def titles(files):
    return files if files is None else [f['title'] for f in files]


trakt = [show(1), movie(2), show(3)]
check('nothing of ours: as Trakt says', hearts.merge(trakt) is trakt)
check('Trakt away, nothing of ours', hearts.merge(None), None)
hearts.set_heart(True, 'show:9', {'tmdb': 9}, show(9))
time.sleep(0.01)
hearts.set_heart(True, 'movie:8', {'tmdb': 8}, movie(8))
check('ours first, the newest in front', titles(hearts.merge(trakt)), ['M8', 'S9', 'S1', 'M2', 'S3'])
check('only series', titles(hearts.merge([show(1), show(3)], kind='show')), ['S9', 'S1', 'S3'])
check('Trakt away: ours are there', titles(hearts.merge(None)), ['M8', 'S9'])
hearts.set_heart(False, 'show:1', {'tmdb': 1}, None)
check('taken off, though Trakt still has it', titles(hearts.merge(trakt)), ['M8', 'S9', 'M2', 'S3'])
hearts.seen([show(9), show(3)])
hearts.seen([show(3)])
check('taken off on another device', titles(hearts.merge([show(3)])), ['M8', 'S3'])
hearts.set_heart(True, 'show:1', {'tmdb': 1}, show(1))
check('and back on', titles(hearts.merge([show(3)])), ['S1', 'M8', 'S3'])
check('old ones go back to Trakt\'s place', titles(hearts.merge(trakt, now=time.time() + 30 * 86400)), ['S1', 'M2', 'S3', ][0:3]
      if watching.linked() else titles(hearts.merge(trakt, now=time.time() + 30 * 86400)))

# Trakt is told, once, and again when it did not listen
told, answers = [], [OSError('away'), None, None, None, None, None]


def tell(path, body):
    answer = answers.pop(0)
    if answer:
        raise answer
    told.append((path, body))


real = watching.linked, watching.tell
watching.linked, watching.tell = lambda: True, tell
check('Trakt away', hearts.tell(lambda *a: None), False)
check('later', hearts.tell(lambda *a: None), True)
check('each once', len(told), 2)
check('nothing left', (hearts.tell(lambda *a: None), len(told)), (True, 2))
watching.linked, watching.tell = real

# changed on the TV itself (card_menu.py)
from resources.lib import card_menu, ui  # noqa: E402
told.clear()
hearts.threading = types.SimpleNamespace(Thread=lambda target, args, **k: types.SimpleNamespace(start=lambda: target(*args)), RLock=None)
watching.linked, watching.tell = lambda: True, lambda path, body: told.append((path, body))
hearts.redraw = lambda *a: None
hearts.set_heart(True, 'show:44', {'tmdb': 44}, show(44))
card = {'kind': 'tvshow', 'path': 'x', 'tmdb': '44', 'title': 'S44', 'show': '', 'season': 0, 'episode': 0, 'where': 'ListItem.',
        'begun': False, 'watched': False, 'watching': False, 'art': {'poster': 'https://x/p.jpg'}, 'year': '2020', 'imdb': 'tt0044', 'plot': 'A sea.'}
card_menu.look, shown = lambda: dict(card), []
kstate.dialog_open = lambda: False
xbmc.sleep = lambda ms: None
sys.modules['xbmcgui'].getCurrentWindowDialogId = lambda: 9999


def choose(title, entries, **more):
    shown.append([e['label'] for e in entries])
    return len(entries) - 1


ui.select = choose
card_menu.open(lambda *a: None)
check('the menu on a saved show', shown[-1], ['Details', 'Remove from Watchlist'])
check('off here', ('show:44' in hearts.load()['on'], 'show:44' in hearts.load()['off']), (False, True))
check('and on Trakt', told[-1], ('sync/watchlist/remove', {'shows': [{'ids': {'tmdb': 44}}]}))
card_menu.open(lambda *a: None)
check('the menu on any other show', shown[-1], ['Details', 'Add to Watchlist'])
f = hearts.load()['on']['show:44']['f']
check('on here, with what the card told', (f['title'], f['type'], f['year'], f['art'], f['uniqueid'], f['plot']),
      ('S44', 'tvshow', 2020, {'poster': 'https://x/p.jpg'}, {'tmdb': '44', 'imdb': 'tt0044'}, 'A sea.'))
check('the phones can read it', {k: phone.short(f)[k] for k in ('k', 'id', 't', 'im')}, {'k': 'show', 'id': '44', 't': 'S44', 'im': 'tt0044'})
check('and Trakt gets it', told[-1], ('sync/watchlist', {'shows': [{'ids': {'tmdb': 44, 'imdb': 'tt0044'}}]}))
check('known at once', 'show:44' in hearts.listed())
card.update(kind='episode', title='The Lighthouse', show='Low Tide', tmdb='45', season=1, episode=2, year='', imdb='', plot='')
card_menu.open(lambda *a: None)
check('an episode saves its series', (shown[-1][-1], hearts.load()['on']['show:45']['f']['title']), ('Add series to Watchlist', 'Low Tide'))
hearts._known = lambda key: {'title': 'From a row', 'file': 'x', 'resume': {'position': 9}, 'customproperties': {'kp.watching': '1', 'tmdb_id': '46'}, 'uniqueid': {'tmdb': '46', 'imdb': 'tt46'}}
card.update(kind='movie', tmdb='46', show='')
card_menu.open(lambda *a: None)
f = hearts.load()['on']['movie:46']['f']
check('a title we have in a row comes from there, without its place', (f['title'], 'resume' in f, f['customproperties']), ('From a row', False, {'tmdb_id': '46'}))
card['tmdb'] = ''
card_menu.open(lambda *a: None)
check('a title without a number: nothing to save', shown[-1][-1], 'Details')
for key in ('show:45', 'movie:46'):
    hearts.set_heart(False, key, {}, None)

# the button on a title's page
props = sys.modules['xbmcgui'].Window(10000)
button = card_menu.PageButton(lambda *a: None)
sys.modules['xbmcgui'].getCurrentWindowDialogId = lambda: kstate.MOVIE_INFO
card.update(kind='tvshow', tmdb='47', title='S47')
button.tick()
check('not saved', props.getProperty('KP.Saved'), '')
props.setProperty('KP.SavePress', '1')
button.tick()
check('pressed: saved, once', (props.getProperty('KP.Saved'), props.getProperty('KP.SavePress'), 'show:47' in hearts.load()['on']), ('1', '', True))
props.setProperty('KP.SavePress', '1')
button.tick()
check('pressed again: off', (props.getProperty('KP.Saved'), 'show:47' in hearts.load()['off']), ('', True))

# X on a card: at once, without a menu
info = {}
real_label, xbmc.getInfoLabel = xbmc.getInfoLabel, lambda name: info.get(name.split('ListItem.')[-1], '')
sys.modules['xbmcgui'].getCurrentWindowDialogId = lambda: 9999
card_menu.hints.selected = lambda: 'ListItem.'
film = {'DBType': 'movie', 'FileNameAndPath': 'plugin://x/?info=play&tmdb_type=movie&tmdb_id=48', 'PercentPlayed': '0'}
info.update(film)
check('a film not saved', card_menu.one_press(), 'on')
card.update(kind='movie', tmdb='48', title='F48')
count = len(shown)
card_menu.open(lambda *a: None)
check('X: saved, no menu', ('movie:48' in hearts.load()['on'], card_menu.one_press(), len(shown) - count), (True, 'off', 0))
card_menu.open(lambda *a: None)
check('X again: off, no menu', ('movie:48' in hearts.load()['off'], card_menu.one_press(), len(shown) - count), (True, 'on', 0))
info['PercentPlayed'] = '40'
check('a film A would play: the menu', card_menu.one_press(), '')
info.update(film, **{'Property(kp.watching)': '1'})
check('Continue Watching: the menu', card_menu.one_press(), '')
info.clear()
info.update({'DBType': 'episode', 'FileNameAndPath': 'plugin://x/?tmdb_id=9'})
check('an episode: the menu', card_menu.one_press(), '')
info.clear()
info.update({'DBType': 'tvshow', 'FolderPath': 'plugin://x/?info=details&tmdb_type=tv&tmdb_id=49'})
check('a series', card_menu.one_press(), 'on')
info.clear()

# More on a title's page
sys.modules['xbmcgui'].getCurrentWindowDialogId = lambda: kstate.MOVIE_INFO
props.setProperty('TMDbHelper.SyncActions.IsAvailable', '1')
card.update(kind='movie', plot='A sea.', begun=True)
card_menu.open(lambda *a: None)
check('More on the page: what is not a button there', shown[-1], ['Play from the beginning', 'Mark as watched', 'Description', 'My lists'])
card.update(kind='tvshow', plot='', begun=False)
props.clearProperty('TMDbHelper.SyncActions.IsAvailable')
count = len(shown)
card_menu.open(lambda *a: None)
check('nothing to choose: no empty menu', len(shown), count)
xbmc.getInfoLabel = real_label
sys.modules['xbmcgui'].getCurrentWindowDialogId = lambda: 9999
hearts.set_heart(False, 'show:44', {'tmdb': 44}, None)
data = hearts.load()
data['off']['show:44'].update(told=False, t=time.time() - 9 * 86400)
check('Trakt never heard: it stays off', titles(hearts.merge([show(44), show(3)], data)), titles(hearts.merge([show(3)], data)))
watching.linked, watching.tell = real

# what a phone may ask
ran = []
xbmc.executebuiltin = lambda text, wait=False: ran.append(text)
kstate.has_media = kstate.has_video = kstate.dialog_open = lambda: False
quiet = lambda *a: None                                                         # noqa: E731
check('a film', phone.watch({'k': 'movie', 'id': '603'}, quiet) and ran[-1],
      'PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=603)')
check('an episode from the start', phone.watch({'k': 'show', 'im': 'tt0903747', 's': 1, 'e': 2, 'start': 1}, quiet) and ran[-1],
      'PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&imdb_id=tt0903747&season=1&episode=2,noresume)')
count = len(ran)
for bad in ({}, {'k': 'movie'}, {'k': 'x', 'id': '1'}, {'k': 'movie', 'id': '1)&x'}, {'k': 'movie', 'im': 'tt1,noresume'},
            {'k': 'show', 'id': '1'}, {'k': 'show', 'id': '1', 's': 'a', 'e': 1}, {'k': 'movie', 'id': '9' * 20}):
    check('refused {}'.format(bad), phone.watch(bad, quiet), False)
check('and nothing ran', len(ran), count)
check('names are only names', phone._clean('  Sa[B]ra\n$INFO[x] ' + 'y' * 50), 'Sa B ra INFO x yyyyyyyyyyyyyyy')
# what Match came to, on the TV
import types                                                                    # noqa: E402
sys.modules.setdefault('xbmcplugin', types.ModuleType('xbmcplugin'))
from resources.lib import ui                                                    # noqa: E402
shown = []
kstate.window = lambda: 10000
ui.card = lambda title, buttons, **k: (shown.append((title, k['kicker'], k['until']())), 0)[1]
box = types.SimpleNamespace(log=quiet, tonight={'k': 'show', 'id': '44', 't': 'Dark', 'both': True, 'at': time.time()})
phone.tonight(box)
check('the match opens on the TV, and Play plays it', (shown[-1], ran[-1], box.tonight),
      (('Dark', 'It is a match', False), 'PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=44&season=1&episode=1)', None))
kstate.has_media = lambda: True
box.tonight = {'k': 'movie', 'id': '9', 't': 'Heat', 'both': False, 'at': time.time()}
phone.tonight(box)
check('not over a film', (len(shown), bool(box.tonight)), (1, True))
box.tonight['at'] -= 30
phone.tonight(box)
check('and not long after it', (len(shown), box.tonight), (1, None))
kstate.has_media = lambda: False
print('all fine')
