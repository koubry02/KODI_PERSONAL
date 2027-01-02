import json,time,sys,urllib.request
def q(m,p):
    r=urllib.request.Request('http://127.0.0.1:8080/jsonrpc',json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(),{'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(r,timeout=9).read())['result']
end=time.time()+float(sys.argv[1]); t0=time.time(); last=None
while time.time()<end:
    try:
        b=q('XBMC.GetInfoBooleans',{'booleans':['Player.Paused','Window.IsVisible(kp_starting.xml)','Window.IsActive(fullscreenvideo)','Player.HasVideo']})
        l=q('XBMC.GetInfoLabels',{'labels':['VideoPlayer.HdrType','Window(Home).Property(kodipersonal.cover_calm)','Window(Home).Property(kodipersonal.starting_name)','Window(Home).Property(kodipersonal.starting_title)','Window(Home).Property(kodipersonal.starting_logo)','Window(Home).Property(kodipersonal.starting_fanart)']}); tt=q('XBMC.GetInfoLabels',{'labels':['Player.Time(hh:mm:ss)']})
    except Exception as e: continue
    x=(tuple(b[k] for k in ('Player.Paused','Window.IsVisible(kp_starting.xml)','Window.IsActive(fullscreenvideo)','Player.HasVideo')),tuple(sorted((k.split(".")[-1][:16],v[-30:]) for k,v in l.items() if v)))
    if x!=last: print('%.1f paused=%d cover=%d full=%d video=%d'%((time.time()-t0,)+x[0]),x[1],list(tt.values())[0]); last=x
    time.sleep(.08)
