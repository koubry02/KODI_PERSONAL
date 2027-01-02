# break every start step on purpose: the service must reach its idle loop each time
import os,sys,importlib; H=os.path.dirname(os.path.realpath(__file__)); S=os.path.join(H,'..','..','..','src','service.kodipersonal.setup')
sys.path[:0]=[os.path.join(H,'..'),S]
import stubs, xbmc, xbmcgui
xbmcgui.getCurrentWindowDialogId=lambda:9999
xbmcgui.getCurrentWindowId=lambda:10000
xbmc.getGlobalIdleTime=lambda:0
import types as _t; sys.modules.setdefault('xbmcplugin',_t.ModuleType('xbmcplugin'))
import service as sv
import re
src=open(S+'/service.py').read(); body=src[src.index('def full_pass('):]; body=body[:body.index("if __name__")]
used=set(re.findall(r'\b([a-z_0-9]+)\(',body)); names=[n for n in used if callable(getattr(sv,n,None)) and n not in('log','main','full_pass','_install_startup_timing','update_playing_release','refresh_tabs','_maintenance_may_run')]
print('called in start but not guarded:',sorted(n for n in names if n not in sv.GUARDED_STEPS))
print('guarded but missing:',[n for n in sv.GUARDED_STEPS if not hasattr(sv,n)])
def boom(*a,**k): raise RuntimeError('broken on purpose')
class M:
    requests=set(); rows=None; n=0
    def waitForAbort(s,x=0): return False
    def abortRequested(s): return False
    def idle(s,x): s.n+=1; return s.n>2
    def take(s,n): return False
import threading; threading.Thread.start=lambda self: None     # what runs beside the start is tested elsewhere
keep={n:getattr(sv,n) for n in sv.GUARDED_STEPS}
for n in keep:
    if n!='x': setattr(sv,n,lambda *a,**k:None)
base={n:(lambda *a,**k:None) for n in keep}
bad=0
import types,time
for m,c in (('resources.lib.rows','Keeper'),('resources.lib.season','Shelf'),('resources.lib.hints','ButtonHints'),('resources.lib.tickers',None)):
    mod=importlib.import_module(m)
    if c: setattr(mod,c,lambda *a,**k:types.SimpleNamespace(start=lambda *a:None,stop=lambda *a:None))
    else: mod.build=lambda *a:[]
for n in list(keep)+['ALL']:
    for k in keep: setattr(sv,k,boom if n in(k,'ALL') else (lambda *a,**kw:(True if False else None)))
    if n!='full_pass_due' and n!='ALL': sv.full_pass_due=lambda:True
    sv.ServiceMonitor=M; sv.FAILED_STEPS.clear(); out=[]
    sv.log=lambda m,l=None,out=out: out.append(m)
    t0=time.time()
    try: sv.main()
    except BaseException as e: bad+=1; print('DIED on',n,repr(e)); continue
    if time.time()-t0>1: print(n,round(time.time()-t0,1))
    if not any('service start steps done' in m for m in out) or out[-1]!='Service stopping.': bad+=1; print('no loop:',n,out[-3:])
print('steps broken:',len(keep)+1,'service died:',bad)
assert not bad
