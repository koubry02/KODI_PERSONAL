"""A show's seasons on disk: pages from the copy, newer ones behind it, the episode's own story."""
import json
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')
sys.path[:0] = [os.path.dirname(HERE), SETUP, os.path.join(SETUP, 'resources', 'lib')]
import stubs  # noqa: E402,F401
plugin = types.ModuleType('xbmcplugin')
drawn = []
plugin.setContent = lambda h, c: drawn.append(('content', c))
plugin.setPluginCategory = lambda h, c: drawn.append(('category', c))
plugin.setProperty = lambda h, k, v: drawn.append((k, v))
plugin.addDirectoryItems = lambda h, items, n: drawn.append(('items', n))
plugin.endOfDirectory = lambda *a, **k: drawn.append(('end',))
sys.modules['xbmcplugin'] = plugin
import xbmcvfs  # noqa: E402
ROOM = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(ROOM, p.rstrip('/').rpartition('/')[2], '') if p.endswith('/') else os.path.join(ROOM, os.path.basename(p))
import xbmc  # noqa: E402
import xbmcgui  # noqa: E402
xbmc.getLocalizedString = lambda n: 'Season'
from resources.lib import rows, season  # noqa: E402
import kp_direct  # noqa: E402


class Anything(object):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return lambda *a, **k: Anything()


xbmcgui.ListItem = Anything

bad = []


def check(name, got, wanted):
    print('ok' if got == wanted else 'WRONG', name, '' if got == wanted else '{!r} is not {!r}'.format(got, wanted))
    if got != wanted:
        bad.append(name)


def ep(show, s, e, **more):
    return dict({'type': 'episode', 'title': 'E%d' % e, 'label': 'E%d' % e, 'season': s, 'episode': e, 'plot': 'Own story %d.' % e,
                 'showtitle': 'Low Tide', 'firstaired': '2020-01-%02d' % e, 'filetype': 'file',
                 'file': 'plugin://x/?info=play&tmdb_type=tv&tmdb_id=%s&season=%d&episode=%d' % (show, s, e)}, **more)


rpc = []
answers = {'info=episodes': [ep('8', 2, n) for n in range(1, 61) if n < 29], 'info=seasons': [
    {'type': 'season', 'label': 'Season %d' % n, 'title': 'Season %d' % n, 'season': n, 'showtitle': 'Low Tide', 'filetype': 'directory',
     'file': 'plugin://x/?info=episodes&tmdb_type=tv&tmdb_id=8&season=%d' % n} for n in (1, 2)]}


def directory(path, limit=None):
    rpc.append(path)
    return next((json.loads(json.dumps(v)) for k, v in answers.items() if k in path), None)


rows._directory = directory
home = xbmcgui.Window(10000)
home.setProperty('kodipersonal.shelf', '1')
told = []
xbmc.executebuiltin = lambda what, *a: told.append(what)
ASK = '?info=episodes&tmdb_type=tv&tmdb_id=8&season=2'

check('nothing kept: the other add-on answers', (kp_direct.page(['p', '5', ASK]), [d for d in drawn]), (False, []))
check('but the service hears of it', told[-1], 'NotifyAll(service.kodipersonal.setup,page.8.2)')
shelf = season.Shelf(lambda *a: None)
shelf._renew('8.2', True)
check('asked past our own door', 'kp_fresh=1' in rpc[-1], True)
check('which does not answer that one', kp_direct.page(['p', '5', '?' + rpc[-1].partition('?')[2]]), False)
check('now it is drawn', kp_direct.page(['p', '5', ASK]), True)
check('with everything a page needs', [d for d in drawn if d[0] in ('content', 'category', 'param.season', 'param.info', 'items', 'end')],
      [('param.info', 'episodes'), ('param.season', '2'), ('category', 'Season 2'), ('content', 'episodes'), ('items', 28), ('end',)]
      if sys.version_info >= (3, 7) else None)
shelf._renew('8', True)
del drawn[:]
check('the seasons too', (kp_direct.page(['p', '5', '?info=seasons&tmdb_type=tv&tmdb_id=8']), ('items', 2) in drawn), (True, True))
for odd in ('?info=episodes&tmdb_type=tv&tmdb_id=8', '?info=seasons&tmdb_type=movie&tmdb_id=8', '?info=episodes&tmdb_type=tv&tmdb_id=x&season=1',
            '?info=episodes&tmdb_type=tv&tmdb_id=8&season=2&page=2', '?info=seasons&tmdb_type=tv&query=Low Tide', ASK + '&filter_key=x'):
    check('not ours: ' + odd, kp_direct.page(['p', '5', odd]), False)
check('not without a page', kp_direct.page(['p', '-1', ASK]), False)

f = ep('8', 2, 3, plot='What the whole show is about.')
check('the episode tells its own story', season.told(f)['plot'], 'Own story 3.')
check('the card itself is left alone', f['plot'], 'What the whole show is about.')
check('unknown season: as it was', season.told(ep('9', 1, 1, plot='Show.'))['plot'], 'Show.')
check('a film: as it was', season.told({'type': 'movie', 'file': 'x?tmdb_type=movie&tmdb_id=8', 'plot': 'P'})['plot'], 'P')
ready = rows.prepare('for-you-this-week', '', {'files': [f], 'time': 0})
check('on Home too', [c for c in ready['records'][0][4] if c[0] == 'setPlot'], [('setPlot', ('Own story 3.',))])

check('fresh: nothing to do', shelf._due('8.2', 600), False)
home.setProperty('TMDbHelper.Widgets.Reload', 'later')
check('your history changed: asked again', shelf._due('8.2', 600), True)
home.clearProperty('TMDbHelper.Widgets.Reload')
answers['info=episodes'] = []
shelf._renew('8.2', True)
check('an empty answer never wipes what is there', len(season.kept('8', 2)['files']), 28)
answers.pop('info=episodes')
shelf._renew('8.2', True)
check('nor does none', len(season.kept('8', 2)['files']), 28)
with open(os.path.join(season.folder(), '8.2.json'), 'w') as fh:
    fh.write('{"half')
check('a broken file is no file', season.kept('8', 2), None)
season.KEPT = 3
for n in range(20, 30):
    season.keep(str(n), 1, [ep(str(n), 1, 1)])
season._tidy()
check('only so many stay', len(os.listdir(season.folder())) <= 6, True)

began = time.time()
big = [ep('30', 1, n % 28 + 1, title='T%d' % n, episode=n) for n in range(1, 400)]
season.keep('30', 1, big)
check('a very long season is no trouble', time.time() - began < 2, True)
print('all fine' if not bad else '{} wrong'.format(len(bad)))
sys.exit(1 if bad else 0)
