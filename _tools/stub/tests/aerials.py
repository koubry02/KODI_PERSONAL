"""The views from the air: fetched when nobody uses the TV, piece by piece, in a good order."""
import http.server
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
import xbmc  # noqa: E402
import xbmcgui  # noqa: E402
import xbmcvfs  # noqa: E402
ROOM = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(ROOM, 'aerials')
xbmcgui.WindowXMLDialog = getattr(xbmcgui, 'WindowXMLDialog', object)
from resources.lib import aerials, kstate  # noqa: E402

bad, asked, said = [], [], []


def check(name, got, wanted=True):
    print('ok' if got == wanted else 'WRONG', name, '' if got == wanted else '{!r} is not {!r}'.format(got, wanted))
    if got != wanted:
        bad.append(name)


FILM = bytes(range(256)) * 4000


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        want = self.headers.get('Range')
        asked.append(want)
        at = int(want[6:-1]) if want else 0
        self.send_response(206 if want else 200)
        self.send_header('Content-Length', str(len(FILM) - at))
        self.end_headers()
        try:
            self.wfile.write(FILM[at:])
        except OSError:
            pass

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web)
threading.Thread(target=web.serve_forever, daemon=True).start()
real = aerials.views()
check('38 views, each with its own number, all from GitHub', (len(real), len({v['id'] for v in real}), all(v['url'].startswith('https://github.com/') for v in real)), (38, 38, True))
check('each has a place', [v for v in real if ', ' not in v['name']], [])
LIST = [{'id': 'v%d' % n, 'name': 'Place %d' % (n // 2), 'time': 'night' if n == 3 else 'day', 'url': 'http://127.0.0.1:%d/%d' % (web.server_port, n)} for n in range(8)]
aerials.views = lambda *every: LIST
aerials.chosen = lambda: True
aerials.FIRST = 3
state = {'busy': 0}


class Monitor(object):
    def waitForAbort(self, t=0):
        return False

    def abortRequested(self):
        return False


xbmc.Monitor = Monitor
f = aerials.Fetcher(lambda text, *a: said.append(text))
f._busy = lambda: state['busy'] > 0 and state.__setitem__('busy', state['busy'] - 1) is None and state['busy'] == 0
check('nothing yet', aerials.ready(), [])
one = f._next()
state['busy'] = 3                                   # a button is pressed after two pieces
check('somebody is there: stop', (f.fetch(one), os.path.getsize(aerials._file(one) + '.part')), (False, 2 * aerials.PIECE))
check('that one first, next time', f._next()['id'], one['id'])
check('and only the rest of it', (f.fetch(one), asked[-1], open(aerials._file(one), 'rb').read() == FILM), (True, 'bytes={}-'.format(2 * aerials.PIECE), True))
check('another place next', f._next()['name'] != one['name'])
for _ in range(2):
    f.fetch(f._next())
check('three soon, then not before hours', (len(aerials.ready()), f._next()), (3, None))
for path, *_ in aerials.ready():
    os.utime(path, (1, time.time() - aerials.THEN - 5))
check('then one more', f._next() is not None)
aerials.MOST = 1
check('enough on the disk', f._next(), None)
aerials.MOST, aerials._room = 10 ** 12, lambda: False
check('no room on the disk', f._next(), None)
clips = [('p%d' % n, 'A' if n % 2 else 'B', 'night' if n in (4, 5) else 'day') for n in range(10)]
for hour in (14, 22):
    order = aerials.in_order(clips, hour)
    check('all of them, never the same place twice, at %d' % hour, (sorted(order) == sorted(clips), any(a[1] == b[1] for a, b in zip(order, order[1:]))), (True, False))
check('at night the dark ones first', {c[2] for c in aerials.in_order(clips, 22)[:2]}, {'night'})
kstate._PLAYER[:] = [type('P', (), {'isPlaying': lambda s: True, 'isPlayingVideo': lambda s: True})()]
check('a film plays', (kstate.has_video(), kstate.has_media()), (True, True))
xbmcgui.Window(10000).setProperty(aerials.PLAYING, '1')
check('a view is no film', (kstate.has_video(), kstate.has_media()), (False, False))
print('all fine' if not bad else '{} wrong'.format(len(bad)))
sys.exit(1 if bad else 0)
