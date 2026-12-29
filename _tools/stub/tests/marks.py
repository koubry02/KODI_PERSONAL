"""The tick at once: resources/lib/marks.py and the other rows (history.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'src', 'service.kodipersonal.setup'))
import stubs  # noqa: E402,F401
import xbmcgui  # noqa: E402
from resources.lib import marks  # noqa: E402

home = xbmcgui.Window(10000)
A, B = ('plugin://x/?info=play&tmdb_type=tv&tmdb_id=5&season=1&episode={}'.format(n) for n in (1, 2))
assert marks.key_of(A) == ('show:5', 1, 1)
assert marks.key_of('plugin://x/?tmdb_type=movie&tmdb_id=9') == ('movie:9', None, None)
assert marks.key_of('plugin://x/?info=seasons&tmdb_type=tv&tmdb_id=5') is None
marks.put(True, 'show:5', 1, 1, A)
assert home.getProperty('KP.On.1') == A and home.getProperty('KP.Marks') == '1' and marks.state(A) is True
marks.put(True, 'show:5', 1, 1)                     # history.mark says it again, without the address
assert home.getProperty('KP.On.1') == A
marks.put(True, 'show:5', 1, 2, B)
assert (home.getProperty('KP.On.1'), home.getProperty('KP.On.2')) == (B, A)
marks.put(False, 'show:5', 1, 2, B)                 # and back
assert (home.getProperty('KP.On.1'), home.getProperty('KP.On.2'), home.getProperty('KP.Off.1')) == (A, '', B)
assert marks.state(B) is False and marks.state('') is None and marks.state('else') is None
for n in range(30):
    marks.put(True, 'show:6', 1, n, 'p{}'.format(n))
assert home.getProperty('KP.On.1') == 'p29' and home.getProperty('KP.On.12') == 'p18' and not home.getProperty('KP.On.13')
print('marks: ok')
