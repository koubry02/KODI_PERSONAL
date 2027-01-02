"""Is the source really there (resources/lib/kp_reach.py), and which one is best
(resources/lib/kp_source_rules.py).  Run: python3 _tools/stub/tests/reach.py"""
import http.server
import os
import struct
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup', 'resources', 'lib'))
import kp_reach as r  # noqa: E402
import kp_source_rules as rules  # noqa: E402


def check(what, got, want):
    print('ok   ' if got == want else 'WRONG', what, '' if got == want else '{!r} instead of {!r}'.format(got, want))
    if got != want:
        sys.exit(1)


ASKED = []


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        ASKED.append(self.path)
        path = self.path
        if path == '/slow':
            time.sleep(2.5)
        if path.startswith('/go'):
            self.send_response(302)
            self.send_header('Location', path[3:])
            return self.end_headers()
        if path[1:].isdigit():
            self.send_response(int(path[1:]))
            return self.end_headers()
        if path.startswith('/dv'):                  # a film with the mark of Dolby Vision, 400 bytes in
            body, (start, end) = FILMS[path], [int(n) for n in self.headers['Range'][6:].split('-')]
            self.send_response(206)
            self.send_header('Content-Range', 'bytes {}-{}/{}'.format(start, end, 8 * 10 ** 9))
            part = body[start:end + 1]
            self.send_header('Content-Length', str(len(part)))
            self.end_headers()
            return self.wfile.write(part)
        size = {'/film.mkv': 9 * 10 ** 9, '/clip.mp4': 900 * 1000, '/v0/static/downloading.mp4': 60 * 10 ** 6}.get(path)
        try:
            self.send_response(206 if size else 200)
            self.send_header('Content-Type', 'text/html' if path == '/page' else 'video/mp4')
            if size:
                self.send_header('Content-Range', 'bytes 0-1/{}'.format(size))
            self.send_header('Content-Length', '2')
            self.end_headers()
            self.wfile.write(b'ab')
        except OSError:
            pass


def mark(profile, compat, mkv):
    record = bytes([1, 0, profile << 1, 0x35, compat << 4]) + b'\0' * 19
    if mkv:
        return b'\x1a\x45\xdf\xa3' + b'\0' * 400 + b'\x41\xe7\x84dvcC\x41\xed\x98' + record + b'\0' * 90 + b'\x1f\x43\xb6\x75' + b'f' * 99999
    return struct.pack('>I4s', 32, b'dvcC') + record


def mp4(profile, compat, late):
    film = struct.pack('>I4s', 600000, b'mdat') + b'f' * 599992
    about = struct.pack('>I4s', 232, b'moov') + b'\0' * 192 + mark(profile, compat, False)
    return struct.pack('>I4s', 16, b'ftyp') + b'isomisom' + (film + about if late else about + film)


FILMS = {'/dv5.mkv': mark(5, 0, True), '/dv7.mkv': mark(7, 6, True), '/dv8.mkv': mark(8, 1, True),
         '/dv5.mp4': mp4(5, 0, False), '/dv8.mp4': mp4(8, 1, False), '/dv5late.mp4': mp4(5, 0, True), '/dv10.mp4': mp4(10, 0, False),
         '/dv101.mp4': mp4(10, 1, True)}
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HERE_IS = r._HERE
at, r._HERE, r.PATIENCE = 'http://127.0.0.1:{}'.format(server.server_port), r.re.compile('nowhere$'), 1.0
ask = lambda path, mode='tv': r.fault(at + path, mode)      # noqa: E731
check('a film', ask('/film.mkv'), '')
for name, want in (('dv5.mkv', 1), ('dv7.mkv', 0), ('dv8.mkv', 0), ('dv5.mp4', 1), ('dv8.mp4', 0), ('dv5late.mp4', 1), ('dv10.mp4', 1), ('dv101.mp4', 0)):
    check('the real kind of Dolby Vision, ' + name, ask('/' + name), r.COLOURS if want else '')
check('behind another address', ask('/go/film.mkv'), '')
check('a clip that says not ready', ask('/clip.mp4'), 'a clip')
check('a larger one, by its name', ask('/go/v0/static/downloading.mp4'), 'a clip')
check('a page instead of a film', ask('/page'), 'no film')
check('gone', ask('/404'), 'HTTP 404')
check('the server is ill', ask('/502'), 'HTTP 502')
check('only asks differently', ask('/405'), '')
check('no answer', ask('/slow'), 'no answer')
check('no such server', r.fault('http://127.0.0.1:1/x', 'movies'), 'no server')
check('live TV is not asked', ask('/clip.mp4', 'live'), '')
check('an add-on address neither', r.fault('plugin://x', 'tv'), '')
before, r._HERE = len(ASKED), HERE_IS
check('nothing in this house is asked', [r.fault(u, 'tv') for u in (at + '/404', 'http://localhost/404', 'http://192.168.1.9/x')], ['', '', ''])
r._HERE = r.re.compile('nowhere$')
check('asked once', (ask('/clip.mp4'), len(ASKED)), ('a clip', before))


class Source(object):
    isCached, debridType, seeders, quality, hdr, stremioMetadata = True, '', 0, '', '', None

    def __init__(self, title, gb):
        self.title, self.size = title, int(gb * rules.GB)


def best(*sources, **more):
    return rules.rank([Source(*s) for s in sources], 'tv', {'season': 3}, more.get('group', ''))[0].title


PLAIN, ATMOS = 'Silo.S03E05.2160p.WEB-DL.DDP5.1.HDR.H.265-AAA', 'Silo.S03E05.2160p.WEB-DL.DDP5.1.Atmos.HDR.H.265-BBB'
check('Atmos before a bigger file', best((PLAIN, 14), (ATMOS, 9)), ATMOS)
check('before the group of the episode before', best((PLAIN, 9), (ATMOS, 9), group='aaa'), ATMOS)
check('a little above the range too', best((PLAIN, 14), (ATMOS, 17)), ATMOS)
check('never a tiny one', best((PLAIN, 9), (ATMOS, .4)), PLAIN)
check('HDR before Atmos when only one', best((PLAIN, 9), (ATMOS.replace('.HDR', ''), 9)), PLAIN)
check('4K before both', best((PLAIN, 9), (ATMOS.replace('2160p', '1080p'), 9)), PLAIN)
for name, plays in (('X.2160p.WEB-DL.DV.H265', False), ('X.2160p.WEB-DL.DV.HDR10.H265', True), ('X.2160p.UHD.BluRay.REMUX.DV.TrueHD', True),
                    ('X.2160p.WEB-DL.DV.P8.H265', True), ('X.2160p.DoVi.Profile.8.1.mkv', True), ('X.2160p.DV.P5.HDR.H265', False),
                    ('X.2160p.WEB-DL.DDP5.1.HDR.H265', True), ('X.2160p.WEB-DL.DDP.5.1.H265', True), ('X.S01E05.2160p.HDR', True)):
    check('right colours: ' + name, rules.usable(name), plays)
check('the same group when all else is equal', best((ATMOS, 9), (ATMOS.replace('BBB', 'CCC'), 8), group='ccc'), ATMOS.replace('BBB', 'CCC'))
print('all fine')
