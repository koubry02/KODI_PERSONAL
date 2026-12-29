"""A catalogue and posters of our own for the tests: nothing real, nobody's artwork.  python3 pretend.py 9001"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote
ME = 'http://localhost:%s' % sys.argv[1]
NAMES = ['Slow Thunder', 'Low Tide', 'Glass Coast', 'A House of Wind', 'Ember Valley', 'North by Night', 'Salt Road', 'The Quiet Engine', 'Paper Suns', 'Night Ferry', 'Harbour Nine', 'The Far Orchard']
EPS = ['Homecoming', 'The Long Way Round', 'Salt', 'What the River Said', 'A Door Left Open']
INKS = [('#0d2a4d', '#2f78b8', '#d6ecff', '#25629b', '#1c476f', '#0e2740'), ('#1c2a4a', '#c4684a', '#f4d5a0', '#96604f', '#684a48', '#141a28'), ('#2b2e36', '#7b7f8a', '#eceef2', '#5b5f69', '#41444d', '#15161a'),
        ('#24401f', '#8a9a4a', '#fbf3c8', '#66772f', '#46552a', '#12180c'), ('#1a1040', '#5b3aa0', '#d9c8ff', '#4a2f86', '#332066', '#120a28'), ('#3a1018', '#a5392a', '#f7c46a', '#8a2d24', '#5c1f1c', '#1c0a0c')]
def art(name):
    if name.startswith('f'):
        n = int(re.sub(r'\D', '', name) or 0); c = INKS[n % 6]
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 150" width="185" height="278"><rect width="100" height="150" fill="%s"/><path d="M10 150Q12 98 50 96T90 150Z" fill="%s"/><rect x="42" y="78" width="16" height="26" fill="%s"/><ellipse cx="50" cy="60" rx="21" ry="26" fill="%s"/><path d="M28 60Q24 26 50 28T72 60Q66 44 50 44T28 60Z" fill="%s"/></svg>'
                % (c[4], c[1], '#c99a78', ('#e0b08c', '#a8744f', '#7a4f36', '#f0c9a8')[n % 4], ('#1c1410', '#5a3820', '#20140e', '#8a8580', '#c09050')[n % 5])).encode()
    n = int(re.sub(r'\D', '', name) or 0); wide = name.startswith('w'); c = INKS[n % 6]; x = 40 + n * 13 % 40
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" width="%d" height="%d" preserveAspectRatio="xMidYMax slice"><linearGradient id="a" x2="0" y2="1"><stop stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient><rect width="200" height="200" fill="url(#a)"/><g transform="scale(%s)"><circle cx="%d" cy="34" r="14" fill="%s"/><path d="M0 56Q25 32 50 54T100 50T160 48V200H0Z" fill="%s"/><path d="M0 68Q16 50 32 68T64 66T96 68T128 66T160 66V200H0Z" fill="%s"/><path d="M0 82Q8 70 16 82T32 82T48 81T64 82T80 81T96 82T112 81T128 82T144 81T160 82V200H0Z" fill="%s"/></g></svg>'
            % ('0 0 160 90' if wide else '0 0 120 180', 640 if wide else 342, 360 if wide else 513, c[0], c[1], '1' if wide else '1.7', x, c[2], c[3], c[4], c[5])).encode()
class Web(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = unquote(self.path); kind = 'application/json'; m = re.search(r'/catalog/(\w+)/top/search=(.*)\.json', u); d = re.search(r'/meta/(\w+)/tt0*(\d+)\.json', u)
        if u.endswith('.svg') or u.endswith('.jpg'): out, kind = art(u.split('/')[-1]), 'image/svg+xml'
        elif m:
            q, b = m[2].lower(), 100 if m[1] == 'series' else 200
            out = {'metas': [{'id': 'tt%07d' % (b + i), 'imdb_id': 'tt%07d' % (b + i), 'name': n, 'releaseInfo': '202%d' % (i % 7), 'poster': ME + '/p%d.svg' % i} for i, n in enumerate(NAMES) if q in n.lower() and (i % 2 == (b == 200) or i > 9)]}
        elif d:
            i, ser = int(d[2]) % 100, d[1] == 'series'
            v = [{'season': s, 'episode': e, 'name': EPS[(e + s) % 5], 'released': ('2026-%02d-%02dT00:00:00Z' % (9 + s, e * 4)) if s < 3 else '2027-02-%02dT00:00:00Z' % (e * 3), 'thumbnail': ME + '/w%d.svg' % (e + s)} for s in (1, 2, 3) for e in range(1, 7)]
            out = {'meta': dict({'name': NAMES[i % 12], 'imdb_id': 'tt%07d' % int(d[2]), 'moviedb_id': int(d[2]), 'releaseInfo': '2026', 'imdbRating': '8.%d' % (i % 10), 'runtime': '1h 52min', 'genres': ['Drama', 'Mystery'],
                   'description': 'A mapmaker comes home to a town the sea is slowly taking back, and finds her own handwriting on every map. The harbour keeps its lights on for ships nobody has seen in years, and every tide brings back a street.',
                   'poster': ME + '/p%d.svg' % i, 'background': ME + '/w%d.svg' % i, 'released': '2026-01-01T00:00:00Z', 'trailers': [{'source': 'abcdefghijk'}]}, **({'videos': v} if ser else {}))}
        else: out = {'metas': []}
        out = out if isinstance(out, bytes) else json.dumps(out).encode()
        self.send_response(200)
        for k, v in (('Content-Type', kind), ('Access-Control-Allow-Origin', '*'), ('Content-Length', str(len(out)))): self.send_header(k, v)
        self.end_headers(); self.wfile.write(out)
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), Web).serve_forever()
