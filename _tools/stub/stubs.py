import sys, types, json, os
store={}
xbmc=types.ModuleType('xbmc')
xbmc.LOGINFO=1; xbmc.LOGWARNING=2; xbmc.LOGERROR=3
xbmc.log=lambda m,l=1: None
COND={'System.Platform.UWP':True,'Player.HasMedia':False}
def gcv(c):
    if c.startswith('Control.IsVisible'): return True
    return COND.get(c,False)
xbmc.getCondVisibility=gcv
xbmc.getInfoLabel=lambda x:''; xbmc.getLocalizedString=lambda n:'Season'
xbmc.executebuiltin=lambda x: None
xbmc.getGlobalIdleTime=lambda: 0
SETTINGS={'audiooutput.passthrough':False,'audiooutput.truehdpassthrough':False,'videoplayer.adjustrefreshrate':0,'subtitles.languages':['English'],'subtitles.movie':'','subtitles.tv':''}
calls=[]
def rpc(q):
    q=json.loads(q); m=q['method']; p=q.get('params',{})
    calls.append((m,p))
    if m=='Settings.GetSettingValue':
        k=p['setting']
        if k in SETTINGS: return json.dumps({'result':{'value':SETTINGS[k]}})
        return json.dumps({'result':{'value':False}})
    if m=='Settings.SetSettingValue':
        SETTINGS[p['setting']]=p['value']; return json.dumps({'result':True})
    return json.dumps({'result':{}})
xbmc.executeJSONRPC=rpc
class Monitor:
    def waitForAbort(self,t=0): return False
    def abortRequested(self): return False
xbmc.Monitor=Monitor
xbmc.getSkinDir=lambda:'skin.arctic.fuse.3'
sys.modules['xbmc']=xbmc
xbmcaddon=types.ModuleType('xbmcaddon')
ADDONS={'service.kodipersonal.setup':{},'plugin.video.jacktook':{'trakt_enabled':'true','is_trakt_auth':'false'},'service.subtitles.a4ksubtitles':{}}
class Addon:
    def __init__(self,id='service.kodipersonal.setup'):
        if id not in ADDONS: raise RuntimeError('not installed')
        self.id=id; self.s=ADDONS[id]
    def getAddonInfo(self,k):
        if k=='id': return self.id
        if k=='version': return '1.0.0'
        if k=='path': return '/home/claude/kodi_personal/src/service.kodipersonal.setup'
        if k=='profile': return '/tmp/stub/home/userdata/addon_data/'+self.id
    def getSetting(self,k): return self.s.get(k,'')
    def setSetting(self,k,v): self.s[k]=v
    def getSettingBool(self,k): return self.s.get(k,'true')=='true'
    def setSettingBool(self,k,v): self.s[k]='true' if v else 'false'
xbmcaddon.Addon=Addon
sys.modules['xbmcaddon']=xbmcaddon
xbmcgui=types.ModuleType('xbmcgui')
class Dialog:
    def notification(self,*a,**k): print('NOTIFY',a[:2])
xbmcgui.WindowXMLDialog=object; xbmcgui.Dialog=Dialog; xbmcgui.NOTIFICATION_INFO=xbmcgui.NOTIFICATION_WARNING=xbmcgui.NOTIFICATION_ERROR=0
class Ctl:
    n=0
    def __init__(self,*a,**k):
        Ctl.n+=1; self.i=Ctl.n; self.a=a; self.k=k
        if len(a)>4 and isinstance(a[4],str) and a[4].endswith('.png'): assert os.path.exists(a[4]),a[4]
    def getId(self): return self.i
    def setVisible(self,v): pass
xbmcgui.ControlImage=Ctl; xbmcgui.ControlLabel=Ctl
class Window:
    def __init__(self,i): self.i=i
    def addControls(self,c): print('addControls',len(c))
    def removeControls(self,c): print('removeControls',len(c))
    PROPS={}
    def setProperty(self,k,v): Window.PROPS[(self.i,k)]=v
    def getProperty(self,k): return Window.PROPS.get((self.i,k),'')
    def clearProperty(self,k): Window.PROPS.pop((self.i,k),None)
xbmcgui.Window=Window
xbmcgui.getCurrentWindowId=lambda:10000
sys.modules['xbmcgui']=xbmcgui
xbmcvfs=types.ModuleType('xbmcvfs')
def tp(p):
    return p.replace('special://profile/','/tmp/stub/home/userdata/').replace('special://home/','/tmp/stub/home/')
xbmcvfs.translatePath=tp; xbmcvfs.exists=os.path.exists; xbmcvfs.mkdirs=lambda p: os.makedirs(p,exist_ok=True)
sys.modules['xbmcvfs']=xbmcvfs
class _Player:
    def __init__(self,*a): pass
    def isPlaying(self): return False
    def isPlayingVideo(self): return False
    def getPlayingFile(self): return ''
xbmc.Player=_Player
