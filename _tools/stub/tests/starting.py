"""The start screen shows what is started (resources/lib/starting.py).
Run: python3 _tools/stub/tests/starting.py"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
from resources.lib import rows, starting as s, tickers, watching  # noqa: E402


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


PLAY = '?info=play&tmdb_type=tv&tmdb_id=77&season=1&episode=2'
check('an address', s.key_of(PLAY), 'show:77')
check('a film', s.key_of('plugin://x/?tmdb_id=5&info=play&tmdb_type=movie'), 'movie:5')
check('a card that says it itself', s.key_of('videodb://1', 'episode', '9'), 'show:9')
check('nobody knows', s.key_of('plugin://x/?a=1', '', ''), '')
home = s.threading and tickers.xbmcgui.Window(10000)
home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time(), PLAY))
check('wanted now', s.wanted(home), 'show:77')
home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time() - 999, PLAY))
check('long ago does not count', s.wanted(home), '')


class Cover(tickers.PlayStartCover):
    def __init__(self):
        self.home, self.log = home, lambda *a: None
        self.art, self.key = ('Selected', 'selected.jpg', 'selected.png'), 'movie:1'


def shown():
    return tuple(home.getProperty('kodipersonal.starting_' + k) for k in ('name', 'fanart', 'logo'))


s.threading.Thread = lambda target, **k: type('T', (), {'start': lambda self: target()})()
watching._known = lambda key, *a: {'showtitle': 'Wanted', 'art': {'tvshow.fanart': 'wanted.jpg', 'tvshow.clearlogo': 'wanted.png'}} \
    if key == 'show:77' else None
rows._directory = lambda path: [{'title': 'Asked', 'art': {'fanart': 'asked.jpg'}}] if 'tmdb_id=88' in path else None
cover = Cover()
home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time(), PLAY))
cover._dress()
check('A is started while B is selected: A', shown(), ('Wanted', 'wanted.jpg', 'wanted.png'))
home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time(), PLAY.replace('77', '88')))
cover._dress()
check('in no row: asked', shown(), ('Asked', 'asked.jpg', ''))
home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time(), PLAY.replace('77', '99')))
cover._dress()
check('not to be found: plain, never the wrong one', shown(), ('', '', ''))
cover.key = 'show:99'
cover._dress()
check('the one that is selected: its own, at once', shown(), ('Selected', 'selected.jpg', 'selected.png'))
home.clearProperty('kodipersonal.starting_what')
home.setProperty('kodipersonal.starting_title', 'Something else')
cover._dress()
check('by its title, as before', shown(), ('', '', ''))

# A film in HDR goes back to where it began before it is shown.
place = {'at': 0.0}
tickers.xbmc.Player = lambda: type('P', (), {'getTime': lambda self: place['at'], 'seekTime': lambda self, to: place.update(at=to)})()
tickers.xbmc.getCondVisibility = lambda what: what == 'Player.SeekEnabled'
tickers.xbmc.sleep = lambda ms: None


def held(at, spot, seconds, later):
    cover.spot, cover.video_since, place['at'] = spot, time.time() - seconds, at
    cover.where = cover._place()
    place['at'] = later
    cover._back_to_the_start()
    return round(place['at'])


check('from the beginning', held(0.4, 0.0, 2, 2.6), 0)
check('resumed halfway', held(1200.5, 1200.0, 2, 1203), 1200)
check('resumed, but seen at 0 first: near the place, never at 0', held(1200.5, 0.0, 2, 1203) in (1197, 1198), True)
check('moved far meanwhile: left alone', held(0.4, 0.0, 2, 900), 900)
print('all fine')
