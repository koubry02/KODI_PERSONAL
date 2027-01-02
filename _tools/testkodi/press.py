# random buttons on the test TV, watching for faults: monkey.py SEED SECONDS
import json,random,sys,time,urllib.request,os
random.seed(int(sys.argv[1])); end=time.time()+float(sys.argv[2])
LOG='/root/.kodi/temp/kodi.log'
def rpc(m,p=None):
    r=urllib.request.Request('http://127.0.0.1:8080/jsonrpc',json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p or {}}).encode(),{'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(r,timeout=25).read())
key=lambda k:rpc('JSONRPC.NotifyAll',{'sender':'service.kodipersonal.setup','message':'key.'+k})
moves=['Input.Down']*7+['Input.Up']*4+['Input.Right']*6+['Input.Left']*4+['Input.Select']*5+['Input.Back']*4+['Input.Info']
size=os.path.getsize(LOG); n=0; trail=[]; slow=0; seen=set()
films=['/t/Second.Film.2018.mkv','/t/chapters.mkv','/t/Third.Film.2019.mkv']
while time.time()<end:
    r=random.random(); t=time.time()
    try:
        if r<.86: what=random.choice(moves); rpc(what)
        elif r<.97: what='key.'+random.choice(['more','y','menu','view','tabnext','tabprev','play','playermenu']); key(what[4:])
        elif r<.985: what='play'; rpc('Player.Open',{'item':{'file':random.choice(films)}})
        else: what='stop'; [rpc('Player.Stop',{'playerid':p['playerid']}) for p in rpc('Player.GetActivePlayers')['result']]
    except Exception as e:
        print('NO ANSWER',repr(e),trail[-12:]); 
        if 'refused' in repr(e): break
        continue
    d=time.time()-t; n+=1; trail.append(what)
    if d>1.5: slow+=1; print('slow %.1f s'%d,what,trail[-5:])
    time.sleep(random.choice([.08,.15,.3,.6]))
    if os.path.getsize(LOG)>size:
        with open(LOG,errors='replace') as f: f.seek(size); new=f.read()
        size=os.path.getsize(LOG)
        for l in new.split('\n'):
            low=l.lower()
            if ('traceback' in low or 'exception' in low or 'error type' in low or 'error contents' in low or ('kodipersonal' in low and ('fail' in low or ' error ' in low or 'could not' in low))) and 'jurialmunkey' not in low and 'urlopen' not in low:
                k=l[60:200]
                if k not in seen: seen.add(k); print('LOG',l[:330],'|',trail[-8:])
print('presses',n,'slow',slow); 
try: print(json.dumps(rpc('GUI.GetProperties',{'properties':['currentwindow','currentcontrol']})['result']))
except Exception as e: print('END',e)
