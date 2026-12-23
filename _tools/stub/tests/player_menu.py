import sys,types
sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', '..', 'src', 'service.kodipersonal.setup'))
x=types.ModuleType('xbmc'); g=types.ModuleType('xbmcgui'); v=types.ModuleType('xbmcvfs'); a=types.ModuleType('xbmcaddon'); pl=types.ModuleType('xbmcplugin')
sys.modules.update(xbmc=x,xbmcgui=g,xbmcvfs=v,xbmcaddon=a,xbmcplugin=pl)
P={}; RAN=[]; ST={'play':True,'card':False,'s':'1','e':'1'}
class Win:
    def __init__(s,*k): pass
    def getProperty(s,k): return P.get(k,'')
    def setProperty(s,k,val): P[k]=val
    def clearProperty(s,k): P.pop(k,None)
class Player:
    def __init__(s): pass
    def getPlayingFile(s): return 'http://x'
    def isPlaying(s): return ST['play']
    def isPlayingVideo(s): return ST['play']
x.LOGINFO=x.LOGERROR=x.LOGWARNING=1; x.Player=Player; g.Window=Win; g.WindowXMLDialog=object; g.WindowXML=object; x.Monitor=object
x.executebuiltin=RAN.append
x.getCondVisibility=lambda c: ST['play'] if c=='Player.HasVideo' else ST['card'] if 'playing_next' in c else False
x.getInfoLabel=lambda k: {'VideoPlayer.Season':ST['s'],'VideoPlayer.Episode':ST['e'],'VideoPlayer.TVShowTitle':'Show','VideoPlayer.Title':'T'}.get(k,'')
from resources.lib import player_menu as m, autoplay
T=[1000.0]; m.time=types.SimpleNamespace(time=lambda:T[0])
p=m.PlayerMenu(lambda *k:None)
def go(n):
    for _ in range(n): T[0]+=1; p.tick()
P[m.SLEEP_PROPERTY]='23:00'; P[m.STOP_AFTER_PROPERTY]='Show|1|1'
go(5); assert len(P)==2
ST['card']=True; go(1); assert 'Action(Back)' in RAN; ST['card']=False
ST['play']=False; go(20); assert len(P)==2,'kept while the episode ends'
ST['play']=True; ST['e']='2'; go(2); assert m.STOP_AFTER_PROPERTY not in P and m.SLEEP_PROPERTY in P,'sleep timer runs on'
ST['card']=True; n=len(RAN); go(2); assert len(RAN)==n,'next episode keeps its card'
ST['play']=False; go(290); assert m.SLEEP_PROPERTY in P; go(20); assert m.SLEEP_PROPERTY not in P and any('CancelAlarm' in r for r in RAN)
# autoplay honours "stop after this episode"
ad=types.SimpleNamespace(getSettingBool=lambda k:True,setSettingBool=lambda k,b:OFF.append(k)); OFF=[]
g.Dialog=lambda: types.SimpleNamespace(notification=lambda *k:None); g.NOTIFICATION_WARNING=1
a.Addon=lambda i: types.SimpleNamespace(getSetting=lambda k:'')
u=autoplay.UpNextAutoplay(ad,lambda *k:None,lambda *k:{},None)
u.current={'showtitle':'Show','season':1,'episode':1}; P['kodipersonal.stop_after']='Show|1|1'; u._on_ended(1); assert u.pending_end is None
P.clear(); u._on_ended(1); assert u.pending_end==1
for n in range(3): u.awaiting_start=0.0; u._check_watchdog(); assert bool(OFF)==(n==2)
print('ok')
