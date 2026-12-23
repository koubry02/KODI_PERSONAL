# keepsafe.py: good files are copied, cut-short ones put back, nothing else touched.
import os, sys, types, tempfile, shutil
HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup'))
sys.modules['xbmcvfs'] = types.ModuleType('xbmcvfs')
from resources.lib import keepsafe as k
R = tempfile.mkdtemp(); J = 'plugin.video.jacktook'; F = os.path.join(R, J, 'settings.xml'); C = os.path.join(R, k.OWN, 'kept', J + '.xml')
for a in k.ADDONS[:4]: os.makedirs(os.path.join(R, a))
A, B = b'<settings version="2"><setting id="t">one</setting></settings>', b'<settings version="2"><setting id="t">two</setting></settings>'
put = lambda d: open(F, 'wb').write(d); get = lambda p: open(p, 'rb').read() if os.path.exists(p) else None
run = lambda: k.check(lambda *a: None, R, 0)
def eq(n, a, b): print('ok' if a == b else 'FAIL', n); assert a == b, (a, b)
put(A[:30]); eq('cut, no copy: starts anew', (run(), get(F)), ([J], None))
put(A); eq('good: copied', (run(), get(C)), ([], A)); put(B); eq('changed: copied again', (run(), get(C)), ([], B))
for name, bad in (('cut', B[:40]), ('empty', b''), ('zeros', b'\0' * 500), ('other', b'<html/>')):
    put(bad); eq(name + ': put back', (run(), get(F), get(C)), ([J], B, B))
os.remove(F); eq('removed on purpose: stays away', (run(), get(F)), ([], None))
put(b'<sett'); k.time = types.SimpleNamespace(sleep=lambda s: put(A)); eq('was being written: left alone', (run(), get(F), get(C)), ([], A, A))
shutil.rmtree(R)
