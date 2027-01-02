# Python 3.8 with what Kodi on the Xbox refuses: ctypes, os.fsync, platform calls, resolve()
import sys,os,shutil,types,importlib,platform,pathlib,builtins
sys.path.insert(0,'/tmp/stub'); import stubs
sys.path.insert(0,'/home/claude/kodi_personal/src/service.kodipersonal.setup')
import service as S
shutil.rmtree('/tmp/x38',ignore_errors=True); os.makedirs('/tmp/x38',exist_ok=True)
A={'skin.arctic.fuse.3':'/tmp/up_skin.arctic.fuse.3','plugin.video.jacktook':'/tmp/up_plugin.video.jacktook','plugin.video.themoviedb.helper':'/tmp/up_plugin.video.themoviedb.helper'}
for a,p in A.items(): shutil.copytree(p,'/tmp/x38/'+a)
S._addon_path=lambda a:'/tmp/x38/'+a if a in A else None
mode=sys.argv[1]
if mode=='upgrade':      # what is on his Xbox now: 1.0.45's version of the edit
    old=open('/tmp/x38/plugin.video.jacktook/lib/search.py').read()
    import subprocess
    src=subprocess.check_output(['git','show',sys.argv[2] if len(sys.argv)>2 else '270d8c2:src/service.kodipersonal.setup/service.py'],cwd='/home/claude/kodi_personal').decode()
    ns=dict(S.__dict__); exec(compile(src,'old','exec'),ns); ns['_addon_path']=S._addon_path; ns['apply_branding']()
    assert len(sys.argv)>2 or 'cancel_futures=True)\n        return False' in open('/tmp/x38/plugin.video.jacktook/lib/search.py').read(),'old state'
S.apply_branding(); n=S.apply_branding(); print(mode,'second pass changes',n)
J='/tmp/x38/plugin.video.jacktook/'; H='/tmp/x38/plugin.video.themoviedb.helper/resources/'
os.name='nt'; real=builtins.__import__
def imp(name,*a,**k):
    if name=='ctypes': raise FileNotFoundError("Could not find module 'kernel32'")
    return real(name,*a,**k)
def no(*a,**k): raise AttributeError("module '_winapi' has no attribute 'CreateProcess'")
text=open(J+'lib/torrserver_builtin/_backends.py').read()
builtins.__import__=imp; platform.system=platform.machine=platform.uname=no
m=types.ModuleType('lib.utils.kodi'); m.utils=types.ModuleType('u'); 
for n,mod in (('lib',types.ModuleType('lib')),('lib.utils',types.ModuleType('x')),('lib.utils.kodi',m)): sys.modules[n]=mod
ns={'__name__':'b','__file__':J+'lib/torrserver_builtin/_backends.py'}; exec(compile(text,'b','exec'),ns); assert ns['platform_key']() is None; print('background part imports')
builtins.__import__=real; os.name='posix'
s=open(J+'lib/search.py').read(); i=s.index('class _KpPool'); j=s.index('def _kp_completed'); from concurrent.futures import ThreadPoolExecutor
ns={'ThreadPoolExecutor':ThreadPoolExecutor}; exec(s[i:j],ns)
with ns['_KpPool'](2) as p: f=p.submit(lambda:7)
print('play search pool ok',f.result(), sys.version.split()[0])
del os.fsync; pathlib.Path.resolve=no
s=open(J+'lib/db/pickle_db.py').read(); assert 'hasattr(os, "fsync")' in s; compile(s,'p','exec')
s=open(H+'tmdbhelper/lib/collections/database.py').read().split('\nclass ')[0]; s='\n'.join(l for l in s.split('\n') if not l.startswith('from tmdb')); ns={'__file__':H+'tmdbhelper/lib/collections/database.py'}; exec(s,ns); print(str(ns['DATABASE_PATH'])[-40:])
for r,_,fs in os.walk('/tmp/x38'):
    for f in fs:
        if f.endswith('.py') and '/tests/' not in r: compile(open(os.path.join(r,f),encoding='utf-8-sig').read(),f,'exec')
assert not [1 for r,_,fs in os.walk('/home/claude/kodi_personal/src') for f in fs if f.endswith('.py') and 'cancel_futures' in open(os.path.join(r,f)).read().replace('try:\n                    pool.shutdown(wait=False, cancel_futures=True)','').replace('cancel_futures=True)\\n','')]
