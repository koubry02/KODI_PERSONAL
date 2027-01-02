"""Play goes straight to Jacktook (resources/lib/kp_direct.py).
Run: python3 _tools/stub/tests/straight.py"""
import json
import os
import sys
from urllib.parse import parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup', 'resources', 'lib')
sys.path[:0] = [os.path.join(HERE, '..'), SRC]
import stubs  # noqa: E402,F401
import kp_direct as d  # noqa: E402


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def parts(query):
    url = d.address(query)
    return url and {k: v[0] for k, v in parse_qs(url.partition('?')[2]).items()}


film = parts('?info=play&tmdb_type=movie&tmdb_id=603&widget=true')
check('a film', (film['mode'], json.loads(film['ids']), film['kp_ask']), ('movies', {'tmdb_id': '603'}, '1'))
show = parts('?info=play&tmdb_type=tv&tmdb_id=1399&season=0&episode=12')
check('an episode, specials too', (show['mode'], json.loads(show['tv_data'])), ('tv', {'name': '', 'episode': '12', 'season': '0'}))
for what, query in (('a show without an episode', '?info=play&tmdb_type=tv&tmdb_id=5'), ('no number', '?info=play&tmdb_type=movie&imdb_id=tt1'),
                    ('the old way was asked for', '?info=play&tmdb_type=movie&tmdb_id=5&kp_way=old'),
                    ('a player by name', '?info=play&tmdb_type=movie&tmdb_id=5&player=x.json'),
                    ('something else', '?info=details&tmdb_type=movie&tmdb_id=5')):
    check(what + ': the old way', d.address(query), None)

done = []
plugin = sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
plugin.setResolvedUrl = lambda handle, good, item: done.append((handle, good))
import xbmcgui  # noqa: E402
xbmcgui.ListItem = lambda **k: k
QUERY = '?info=play&tmdb_type=movie&tmdb_id=603'
check('our service does not run: the old way', (d.go(['x', '4', QUERY]), done), (False, []))
xbmcgui.Window(10000).setProperty('kodipersonal.straight', '1')
check('straight', (d.go(['x', '4', QUERY]), done), (True, [(4, True)]))
check('nobody to answer to: the old way', d.go(['x', '-1', QUERY]), False)
print('all fine')
