# how long from a press to the thing on screen, while a film plays: speed.py ROUNDS
import json,sys,time,urllib.request,statistics as S
def rpc(m,p=None):
    r=urllib.request.Request('http://127.0.0.1:8080/jsonrpc',json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p or {}}).encode(),{'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(r,timeout=25).read()).get('result')
def yes(c): return list(rpc('XBMC.GetInfoBooleans',{'booleans':[c]}).values())[0]
def lab(c): return list(rpc('XBMC.GetInfoLabels',{'labels':[c]}).values())[0]
def act(a): rpc('Input.ExecuteAction',{'action':a})
def note(k): rpc('JSONRPC.NotifyAll',{'sender':'service.kodipersonal.setup','message':k})
def wait(c,limit=12):
    t=time.time()
    while time.time()-t<limit:
        if yes(c): return time.time()-t
        time.sleep(.004)
    return None
out={}
def add(n,v): out.setdefault(n,[]).append(v)
def clean():
    for _ in range(6):
        if yes('!System.HasVisibleModalDialog + !Window.IsVisible(videoosd)'): return
        act('back'); time.sleep(.35)
for r in range(int(sys.argv[1])):
    clean(); time.sleep(.6)
    act('osd'); add('controls open',wait('Window.IsVisible(videoosd)')); time.sleep(.5)
    for i in range(3):
        c=lab('System.CurrentControlID'); act('right'); t=time.time()
        while lab('System.CurrentControlID')==c and time.time()-t<3: time.sleep(.004)
        add('one step right',time.time()-t)
    act('down'); add('down: row open',wait('Window.IsVisible(1140) | Window.IsVisible(videobookmarks) | Window.IsVisible(1141)')); add('down: cards there',wait('Integer.IsGreater(Container(7000).NumItems,0) + !Container(7000).IsUpdating',8))
    clean(); time.sleep(.6)
    for k,n in (('player_subtitles','subtitles list'),('player_audio','audio list'),('player_menu','playback menu')):
        note(k); add(n,wait('System.HasActiveModalDialog')); time.sleep(.6)
        c=lab('System.CurrentItem'); act('back'); add(n+' closes',wait('!System.HasActiveModalDialog')); time.sleep(.5)
for k,v in out.items(): g=[x for x in v if x is not None]; print('%-24s median %5.0f ms  worst %5.0f ms  missed %d'%(k,1000*S.median(g) if g else -1,1000*max(g) if g else -1,len(v)-len(g)))
