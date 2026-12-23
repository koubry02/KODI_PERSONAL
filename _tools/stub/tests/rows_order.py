# The keeper's order: rows on screen first, the rest only when nobody presses anything, nothing during a film.
import os, sys, types, threading, time as T
HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup'))
m = {n: types.ModuleType(n) for n in ('xbmc', 'xbmcgui', 'xbmcaddon', 'xbmcvfs', 'xbmcplugin')}; sys.modules.update(m); x, g = m['xbmc'], m['xbmcgui']
x.LOGINFO = x.LOGWARNING = x.LOGERROR = 1; x.log = lambda *a: None; m['xbmcvfs'].translatePath = lambda p: '/tmp/none/'
now, idle, film, done, props, events = [1000.0], [0], [False], [], {}, []
class Mon:
    def waitForAbort(s, t):
        now[0] += t; idle[0] += t
        while events and now[0] >= events[0][0]: events.pop(0)[1]()
        return now[0] > END[0]
    def abortRequested(s): return now[0] > END[0]
B = 1e6; END = [0]; x.Monitor = Mon; x.getGlobalIdleTime = lambda: idle[0]
g.Window = lambda i: types.SimpleNamespace(getProperty=lambda k: props.get(k, ''), setProperty=props.__setitem__, clearProperty=lambda k: props.pop(k, None))
from resources.lib import rows
rows.time = types.SimpleNamespace(time=lambda: now[0], strftime=T.strftime); rows.kstate = types.SimpleNamespace(has_video=lambda: film[0])
SRC = {'b%d' % i: 'x?info=discover%d' % i for i in range(6)}; SRC['trakt'] = 'x?info=trakt_ondeck'
rows.sources = lambda: SRC
def go(events_, end, entries=True):
    done[:] = []; props.clear(); now[0] = B; idle[0] = 99; film[0] = False; END[0] = B + end; events[:] = sorted(((B + t, f) for t, f in events_), key=lambda e: e[0])
    data = {k: {'time': 0, 'files': []} for k in SRC} if entries else {}
    rows.load = lambda r: data.get(r)
    k = rows.Keeper(lambda *a: None); k._new_day = lambda d: None; k._sweep = lambda: None; k.START_DELAY = 0
    def one(r, p, asked): done.append((r, round(now[0] - B, 1), asked)); now[0] += 5; idle[0] += 5; data[r] = {'time': now[0], 'files': []}
    k._one = one; K[0] = k; k._loop(); return [d[0] for d in done]
K = [None]; press = lambda: idle.__setitem__(0, 0)
def eq(n, a, b): print('ok' if a == b else 'FAIL', n, a if a != b else ''); assert a == b
eq('nobody there: all, one after the other', len(go([], 60)), 7)
r = go([(12, lambda: K[0].request('trakt'))], 100); eq('asked while busy: next in line', (r.index('trakt') <= 3, len(r)), (True, 7)); assert [d for d in done if d[0] == 'trakt'][0][2]
r = go([(t, press) for t in range(0, 100)], 100); eq('somebody browses: only the Trakt row is fetched', r, []) if not r else eq('somebody browses: browse rows wait', [i for i in r if i != 'trakt'], [])
go([(t, press) for t in range(0, 60)] + [(61, lambda: None)], 160); eq('then all of them', len(done), 7); assert min(d[1] for d in done if d[0] != 'trakt') > 60
go([(0.1, lambda: film.__setitem__(0, True)), (90, lambda: film.__setitem__(0, False))], 160); eq('film: nothing until it ends', (len(done), min(d[1] for d in done) >= 90), (7, True))
r = go([(0.1, lambda: props.__setitem__('KP.Fetching.b1', str(B)))], 60, entries=False); eq('first start: a row the screen is fetching is left out', 'b1' in r, False)
eq('unknown row asked: ignored', len(go([(1, lambda: K[0].request('nope'))], 60)), 7)
