# subtitle_search.py: found, none, only other languages, film or choice changed, add-on missing.
import os, sys, types, json
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup'))
W, P = {}, {}
x = types.ModuleType('xbmc'); g = types.ModuleType('xbmcgui'); a = types.ModuleType('xbmcaddon'); v = types.ModuleType('xbmcvfs')
x.LOGINFO = x.LOGWARNING = x.LOGERROR = 1; x.log = lambda *a: None
class Player:
    def isPlayingVideo(s): return bool(W['film'])
    def getPlayingFile(s): return W['film']
    def setSubtitles(s, p): W['set'].append(p)
class Monitor:
    def waitForAbort(s, t): W['waits'] += 1; W['time'] = '00:00:02'; return False
class Window:
    def __init__(s, i): pass
    def getProperty(s, k): return P.get(k, '')
    def setProperty(s, k, val): P[k] = val
    def clearProperty(s, k): P.pop(k, None)
class Dialog:
    def notification(s, *a): W['said'].append(a[1])
x.Player, x.Monitor, g.Window, g.Dialog, g.NOTIFICATION_INFO = Player, Monitor, Window, Dialog, ''
x.getInfoLabel = lambda k: W['time']
x.executeJSONRPC = lambda s: json.dumps({'result': {'value': W['choice']}})
def addon(i):
    if W['missing']: raise RuntimeError('no such add-on')
    return types.SimpleNamespace(getAddonInfo=lambda k: '/none')
a.Addon = addon; v.translatePath = lambda p: p
sys.modules.update(xbmc=x, xbmcgui=g, xbmcaddon=a, xbmcvfs=v)
class Api:
    core = types.SimpleNamespace(kodi=types.SimpleNamespace(notification=None))
    def quick_search(s, p): W['asked'].append(p['languages']); raise RuntimeError('site down')
    def search(s, p):
        if W['during']: W['during']()
        return W['rows']
    def download(s, r): return r.get('path')
pk = types.ModuleType('a4kSubtitles'); ap = types.ModuleType('a4kSubtitles.api'); ap.A4kSubtitlesApi = Api
sys.modules.update({'a4kSubtitles': pk, 'a4kSubtitles.api': ap})
import subtitle_search as s
def run(name, want, **k):
    W.clear(); W.update(film='a.mkv', time='', choice='French', rows=[], during=None, missing=False, set=[], said=[], asked=[], waits=0); W.update(k)
    try: s.main('French')
    except RuntimeError: assert W['missing']
    got = (W['set'], W['said']); print('ok' if got == want else 'FAIL', name, got); assert got == want; P.pop('kodipersonal.subs_ours', None); assert not P, 'left a mark behind'
FR, EN = {'lang': 'French', 'path': '/fr'}, {'lang': 'English', 'path': '/en'}
NONE = ['None in French for this video']
run('found, waits for the picture', (['/fr'], []), rows=[EN, FR])
run('first download empty, second used', (['/fr'], []), rows=[{'lang': 'French', 'path': ''}, FR])
run('nothing', ([], NONE))
run('only English: not used', ([], NONE), rows=[EN])
run('another film meanwhile', ([], []), rows=[FR], during=lambda: W.update(film='b.mkv'))
run('turned off meanwhile', ([], []), rows=[FR], during=lambda: W.update(choice='none'))
run('stopped meanwhile', ([], []), rows=[], during=lambda: W.update(film=''))
run('add-on missing', ([], []), missing=True)
