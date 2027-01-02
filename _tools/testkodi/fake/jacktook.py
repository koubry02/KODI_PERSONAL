import sys, traceback, time
import xbmc
from urllib.parse import parse_qsl
try:
    q=dict(parse_qsl(sys.argv[2][1:]))
    if q.get('action')=='eptest':
        ARGS=[q['ep'],q['os'],q['oe'],q['slow']]
        import xbmcvfs
        exec(open(xbmcvfs.translatePath('special://home/addons/plugin.video.jacktook/eptest.py')).read())
    elif q.get('action')=='search':
        import lib.search as S
        from lib.domain.torrent import TorrentStream
        try: F=open('/t/films').read().split()      # other films for one test
        except OSError: F=['/t/Third.Film.2019.mkv','/t/Second.Film.2018.mkv']
        def fake(*a,**k):
            xbmc.sleep(2500)
            return [TorrentStream(title='Test %d 2160p'%i,type='Direct',indexer='T',url='file://'+f if 0 else f,quality='4K',isCached=True,size=9000000000) for i,f in enumerate(F*4)]
        S.search_client=fake
        S._process_search_results=lambda r,*a,**k:r
        S.check_debrid_cached=lambda q,r,*a,**k:r
        S.build_media_metadata=lambda *a,**k:{}
        S._prepare_stremio_results=lambda r,**k:r
        import lib.player as P
        def seg(self): self.skip_intro_segments={'intro':{'start_ms':60000,'end_ms':120000}}
        P.JacktookPLayer.fetch_introdb_segments=seg
        import lib.clients.tmdb.utils.utils as U, time as _t
        from types import SimpleNamespace as N
        def tg(path, p=None):  # NoSuchTitle
            _t.sleep(.15); n=str(p.get('id') if isinstance(p,dict) else p)
            if n in ('9007','None'): return None
            T=['Low Tide','Slow Thunder','Glass Coast','Northbound','Third Bell','Ember']
            nm=T[(int(n)-9000)%6]
            if path=='episode_details': return N(name='Part %s'%p['episode'], air_date='2025-01-02')
            return N(name=nm,title=nm,original_language='en',release_date='2020-01-02',first_air_date='2020-01-02',external_ids=N(imdb_id='tt'+n,tvdb_id='7'),overview='A story.',poster_path='',backdrop_path='')
        U.tmdb_get=tg
        ml=P.make_listing
        def mk(d):  # MKLST
            try: return ml(d)
            except BaseException: xbmc.log('MKLST '+traceback.format_exc(), xbmc.LOGERROR); raise
        P.make_listing=mk
        S.run_search_entry(q)
    else:
        from lib.router import addon_router
        addon_router()
except BaseException:
    xbmc.log('JTTEST '+traceback.format_exc(), xbmc.LOGERROR)
