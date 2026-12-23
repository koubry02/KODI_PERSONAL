import sys,types,time
sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', '..', 'src', 'service.kodipersonal.setup'))
x=types.ModuleType('xbmc'); g=types.ModuleType('xbmcgui')
for m in ('xbmcaddon','xbmcvfs','xbmcplugin'): sys.modules[m]=types.ModuleType(m)
sys.modules['xbmc']=x; sys.modules['xbmcgui']=g
x.LOGINFO=x.LOGERROR=x.LOGWARNING=1; x.ENGLISH_NAME,x.ISO_639_1=1,0
N={'fr':'French','en':'English','ar':'Arabic'}; C={'fre':'fr','eng':'en','ara':'ar','french':'fr','english':'en','arabic':'ar'}
x.convertLanguage=lambda s,f: N.get(s,'') if f==1 else C.get(s.lower(),'')
W={'set':{'locale.subtitlelanguage':'original','subtitles.downloadfirst':True},'file':None,'tr':[],'cur':None,'on':False,'ran':[]}
g.WindowXMLDialog=object
x.getCondVisibility=lambda c: bool(W['file']) if 'HasVideo' in c else False
x.executebuiltin=lambda c: W['ran'].append(c)
class P:
    def getPlayingFile(s): return W['file']
    def isPlayingVideo(s): return bool(W['file'])
    def isPlaying(s): return bool(W['file'])
g.WindowXMLDialog=g.WindowXML=object; x.Player=P; x.Monitor=object; g.Window=object
def rpc(m,p):
    if m=='Settings.GetSettingValue': return {'result':{'value':W['set'][p['setting']]}}
    if m=='Settings.SetSettingValue': W['set'][p['setting']]=p['value']; return {}
    if m=='Player.GetProperties': return {'result':{'subtitles':W['tr'],'currentsubtitle':W['tr'][W['cur']] if W['cur'] is not None else {},'subtitleenabled':W['on']}}
    if m=='Player.SetSubtitle':
        if p['subtitle']=='off': W['on']=False
        else: W['cur']=p['subtitle']; W['on']=True
class A:
    def getSetting(s,k): return 'true'
x.getInfoLabel=lambda k:''
from resources.lib import tickers
T=[1000.0]; tickers.time=types.SimpleNamespace(time=lambda:T[0])
s=tickers.SubtitlesAuto(A(),lambda *a:None,rpc)
def go(n=1):
    for _ in range(n): T[0]+=1; s.tick()
def tr(*l): return [{'index':i,'language':a.split('/')[0],'name':a.split('/')[1] if '/' in a else '','isforced':'forced' in a} for i,a in enumerate(l)]
def play(f,tracks,cur=0,on=False): W.update(file=f,tr=tr(*tracks),cur=cur if tracks else None,on=on,ran=[]); go(8)
S=lambda:(W['set']['locale.subtitlelanguage'],W['cur'],W['on'],len(W['ran']))
def eq(a,b,why): print('ok' if a==b else 'FAIL',why,a); assert a==b
play('a',['eng','fre']); eq(S(),('original',0,False,0),'no choice yet: untouched')
W['cur']=1;W['on']=True; go(2); eq(S()[0],'French','turned on French')
play('b',['eng','fre/forced','fre/SDH','fre']); eq(S(),('French',3,True,0),'next film: full French on')
play('c',['eng'],on=True); eq((W['on'],len(W['ran'])),(False,1),'no French: search, never English')
eq(('subtitle_search.py' in W['ran'][0] and W['ran'][0].rstrip(')').endswith('French')),True,'the search is ours, no window'); W['tr']=tr('eng','fre'); W['cur']=1; W['on']=True; go(3); eq((S()[0],len(W['ran'])),('French',1),'found: rule stays, one search')
W['on']=False; go(2); eq(S()[0],'none','turned off')
play('d',['eng','fre'],on=True); eq(S(),('none',0,False,0),'next film: off')
W['file']=None; go(); play('e',['ara','eng'],on=False); eq(S()[2],False,'still off'); W['on']=True; go(2); eq(S()[0],'Arabic','on again in Arabic')
play('f',[]); eq(S()[0],'Arabic','no tracks: rule stays'); play('youtube.com/x',['eng']); eq(len(W['ran']),0,'YouTube: no search')
