# Rows on Home: broken files, no internet, Trakt away, a file somebody is reading, a clock that jumps.
import os, sys, types, json, tempfile, shutil, marshal, time
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
D = tempfile.mkdtemp() + '/'
m = {n: types.ModuleType(n) for n in ('xbmc', 'xbmcgui', 'xbmcaddon', 'xbmcvfs', 'xbmcplugin')}; sys.modules.update(m)
x, g, v, pl = m['xbmc'], m['xbmcgui'], m['xbmcvfs'], m['xbmcplugin']
x.LOGINFO = x.LOGWARNING = x.LOGERROR = 1; x.log = lambda *a: None; x.executebuiltin = lambda c: None
x.getInfoLabel = lambda *a: ''; x.getCondVisibility = lambda *a: False; x.Monitor = object
g.Window = lambda i: types.SimpleNamespace(getProperty=lambda k: '', setProperty=lambda *a: None)
v.translatePath = lambda p: D
A = {'rows': None}
x.executeJSONRPC = lambda s: json.dumps({} if A['rows'] is None else {'result': {'files': A['rows']}})
from resources.lib import rows, rowdraw, files, ratings
T = 'plugin://x/?info=trakt_ondeck'; B = 'plugin://x/?info=trending'
film = {'file': 'plugin://x/?a=1', 'label': 'A', 'title': 'A', 'type': 'movie', 'filetype': 'file'}
def eq(name, a, b): print('ok' if a == b else 'FAIL', name, a if a != b else ''); assert a == b
up = [True]; rows._trakt_answers = lambda: up[0]
from resources.lib import watching; watching.linked = lambda: True
n = lambda r: len(rows.load(r)['files'])
A['rows'] = [film]; rows.refresh('t', T); rows.refresh('b', B); eq('saved', (n('t'), n('b')), (1, 1))
up[0] = False; A['rows'] = []
for _ in range(5): rows.refresh('t', T); rows.refresh('b', B)
eq('Trakt away for long: both rows stay', (n('t'), n('b')), (1, 1))
A['rows'] = None; rows.refresh('t', T); eq('call failed: stays', n('t'), 1)
A['rows'] = []; up[0] = True; rows.refresh('t', T); eq('Trakt is there and the row is empty: believed', n('t'), 0)
A['rows'] = [film]; rows.refresh('t', T); eq('and back', n('t'), 1)
A['rows'] = []; rows.refresh('t', T); eq('empty once: stays', n('t'), 1)
A['rows'] = [film]; rows.refresh('t', T)
good = open(D + 't.json', 'rb').read(); rows.prepare('t', T, rows.load('t')); ready = open(D + 't.ready', 'rb').read()
for name, bad in (('empty', b''), ('zeros', b'\0' * 900), ('cut', good[:len(good) // 2]), ('list', b'[]'), ('null', b'null'), ('number', b'3')):
    open(D + 't.json', 'wb').write(bad); eq('row file {}: made again'.format(name), rows.load('t'), None)
    rows.refresh('t', T); eq('  then fine', n('t'), 1)
    open(D + 'ratings.json', 'wb').write(bad); eq('  scores file', ratings.Store(D).data, {})
for name, bad in (('empty', b''), ('zeros', b'\0' * 900), ('cut', ready[:-20]), ('cut and zeros', ready[:200] + b'\0' * (len(ready) - 200))):
    open(D + 't.ready', 'wb').write(bad); eq('ready copy {}: not used'.format(name), (rows.prepared('t'), rowdraw.show(1, 't')), (None, False))
real, left = os.replace, [4]
def busy(a, b):
    if left[0]: left[0] -= 1; raise PermissionError('in use')
    real(a, b)
files.os = types.SimpleNamespace(replace=busy, path=os.path, remove=os.remove); files.write(D + 'q', 'hello')
eq('file in use for a moment: waits', open(D + 'q').read(), 'hello')
left[0] = 99
try: files.write(D + 'q', 'other'); raise SystemExit('FAIL')
except PermissionError: pass
eq('in use for long: old one stays, nothing left behind', (open(D + 'q').read(), [f for f in os.listdir(D) if 'tmp' in f]), ('hello', []))
entry = {'time': time.time() + 9e6}; eq('clock went back: refreshed', rows.stale(entry, B), True)
shutil.rmtree(D)
