"""Own sources for the screen saver (resources/lib/viewsources.py, aerials.py).
Run: python3 _tools/stub/tests/viewsources.py"""
import http.server
import json
import os
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
import xbmcgui  # noqa: E402
import xbmcvfs  # noqa: E402
ROOM = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(ROOM, p.split('service.kodipersonal.setup/')[-1])
xbmcvfs.listdir = lambda p: ([n for n in os.listdir(p) if os.path.isdir(os.path.join(p, n))],
                             [n for n in os.listdir(p) if os.path.isfile(os.path.join(p, n))])
xbmcgui.WindowXMLDialog = getattr(xbmcgui, 'WindowXMLDialog', object)
from resources.lib import aerials, viewsources as v  # noqa: E402


def check(what, got, want):
    print('ok   ' if got == want else 'WRONG', what, '' if got == want else '{!r} instead of {!r}'.format(got, want))
    if got != want:
        sys.exit(1)


PAGES = {
    '/apple.json': json.dumps({'version': 1, 'assets': [
        {'id': 'A', 'accessibilityLabel': 'Patagonia', 'timeOfDay': 'night', 'url-4K-HDR': 'http://x.test/hdr.mov',
         'url-1080-SDR': 'http://x.test/low.mov', 'url-4K-SDR': 'http://x.test/a.mov'},
        {'id': 'B', 'accessibilityLabel': 'Dubai', 'url-1080-H264': 'http://x.test/b.mov'}, {'id': 'C', 'pointsOfInterest': {'0': 'X'}}]}),
    '/old.json': json.dumps([{'id': '1', 'assets': [{'url': 'http://x.test/c.mov', 'accessibilityLabel': 'London', 'timeOfDay': 'day'}]}]),
    '/plain.txt': 'http://x.test/one_drone.mp4\n\nrelative/two.mp4\nnot a link\nhttp://x.test/page.html\nhttp://x.test/one_drone.mp4\n',
    '/list.m3u': '#EXTM3U\n#EXTINF:-1,Alps at dawn\nhttp://x.test/alps.mp4\n', '/page': '<html>hello</html>',
    '/a.csv': 'url,name\nhttp://x.test/r.mp4,Reef\n"Dunes","http://x.test/d.mov"\n',
    '/tvos27.json': json.dumps({'assets': [{'id': 'Z', 'accessibilityLabel': 'Nile Delta', 'url-4K-SDR': 'https://sylvan.apple.com/z.mov', 'url-4K-HDR': 'x',
                                            'pointsOfInterest': {'0': 'Z_0', '90': 'Z_90', '120': 'gone'}}]}),
    '/tvos27_strings.json': json.dumps({'Z_0': 'Over the Alps', 'Z_90': 'Over the sea'}), '/comm2_strings.json': '{}',
    '/comm1_strings.json': json.dumps({'video_inspire_florida_miami_brickell_sunset_00036_0': 'Miami at dusk'}), '/bad.json': '[1, {"a": null}]'}


class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        found = PAGES.get(self.path)
        self.send_response(200 if found or self.path == '/film' else 404)
        self.send_header('Content-Type', 'video/mp4' if self.path == '/film' else 'text/plain')
        self.end_headers()
        self.wfile.write((found or '').encode())


web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web)
threading.Thread(target=web.serve_forever, daemon=True).start()
at = 'http://127.0.0.1:%d' % web.server_port
short = lambda s: [(x['name'], x['url'].replace(at, ''), x['time']) for x in s['views']]     # noqa: E731
check('the list of an Aerial screen saver, no HDR', short(v.read(at + '/apple.json')), [('Patagonia', 'http://x.test/a.mov', 'night'), ('Dubai', 'http://x.test/b.mov', 'day')])
check('the older kind', short(v.read(at + '/old.json')), [('London', 'http://x.test/c.mov', 'day')])
check('a plain list, each once', short(v.read(at + '/plain.txt')), [('One drone', 'http://x.test/one_drone.mp4', 'day'), ('Two', '/relative/two.mp4', 'day')])
check('a playlist', short(v.read(at + '/list.m3u')), [('Alps at dawn', 'http://x.test/alps.mp4', 'day')])
check('one video', (v.read('x.test/Cap_Mechant-drone.4k-sdr.mov')['kind'], v.read('x.test/Cap_Mechant-drone.4k-sdr.mov')['name']), ('video', 'Cap Mechant drone'))
check('a video without an ending', v.read(at + '/film')['kind'], 'video')
check('CSV, either way round', short(v.read(at + '/a.csv')), [('Reef', 'http://x.test/r.mp4', 'day'), ('Dunes', 'http://x.test/d.mov', 'day')])
check('a live stream is not fetched', (v.read('http://x.test/cam.m3u8')['kind'], v.read('rtsp://x.test:554/a')['path']), ('live', 'rtsp://x.test:554/a'))
v.LISTS = at + '/'
check('a feed', (v.fetch_feed('apple'), v.feeds()), (1, []))
data = v.load()
data['apple'] = True
v.save(data)
check('switched on, with what is seen when', [(x['name'], x['story'], x['own']) for x in v.feeds()], [('Nile Delta', {'0': 'Over the Alps', '90': 'Over the sea'}, False)])
v.fetch_words()
check('words for the views of Lune', next(x for x in aerials.lune() if x['id'].endswith('00036'))['story'], {'0': 'Miami at dusk'})
data['apple'] = False
v.save(data)
check('a page, a list of nothing', (v.read(at + '/page'), v.read(at + '/bad.json')), (None, None))
try:
    v.read(at + '/gone')
    check('not there', 'no fault', 'a fault')
except OSError:
    pass

usb = os.path.join(ROOM, 'usb')
os.makedirs(os.path.join(usb, 'Trip'))
for name in ('beach.mp4', 'sunset.JPG', 'IMG_2034.jpg', 'notes.txt', '.hidden.mp4', 'Trip/alps_4k.mkv'):
    open(os.path.join(usb, name), 'w').close()
check('a folder, and the folders in it', [(n, os.path.exists(p)) for p, n, *_ in v.in_folder(usb)], [('', True), ('Beach', True), ('Sunset', True), ('Alps', True)])
check('photos are known', [c[3] for c in v.in_folder(usb)], ['photo', 'disk', 'photo', 'disk'])
check('a folder that is gone', v.in_folder(os.path.join(ROOM, 'nowhere')), [])

check('only Lune to begin with', (len(aerials.views()), aerials.ready()), (38, []))
v.add(v.read(at + '/apple.json'))
v.add(v.read(at + '/apple.json'))
v.add({'kind': 'folder', 'path': usb, 'name': 'usb'})
check('added once', len(v.load()['sources']), 2)
check('the folder plays at once', [n for _p, n, *_ in aerials.ready()], ['', 'Beach', 'Sunset', 'Alps'])
aerials.tell()
check('and is told', xbmcgui.Window(10000).getProperty(aerials.READY), '1')
aerials.FIRST = 3
aerials._room, f = lambda: True, aerials.Fetcher(lambda *a: None)
check('their own are fetched first', f._next()['name'] in ('Patagonia', 'Dubai'), True)
os.makedirs(aerials.folder(), exist_ok=True)
for one in aerials.views()[:2]:
    open(aerials._file(one), 'w').close()
check('then those of Lune', f._next().get('own'), None)
data = v.load()
data['lune'] = False
v.save(data)
check('Lune switched off', (f._next(), len(aerials.ready())), (None, 6))
v.remove(at + '/apple.json')
f._next()
check('removed: gone from the disk too', (os.listdir(aerials.folder()), len(aerials.ready())), ([], 4))
with open(xbmcvfs.translatePath(v.FILE), 'w') as fh:
    fh.write('{"sources": [3, {"kind": "list"}, null]')
check('a damaged file', v.load(), {'lune': True, 'apple': False, 'amazon': False, 'sources': []})
print('all fine')
