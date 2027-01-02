import sys,datetime,xbmc,xbmcgui,xbmcplugin
from urllib.parse import parse_qsl
import sys
if 'info=play' in sys.argv[2][1:].split('&'):  # KODIPERSONAL early cover
    try:
        import time
        from xbmc import getCondVisibility
        from xbmcgui import Window
        home = Window(10000)
        home.clearProperty('kodipersonal.cancelled')
        home.setProperty('kodipersonal.starting_what', '%s|%s' % (time.time(), sys.argv[2]))
        if home.getProperty('kodipersonal.cover_ready') == '1' and not getCondVisibility('Player.HasVideo'):
            for key in ('starting_title', 'starting_scope', 'switching'):
                home.clearProperty('kodipersonal.' + key)
            home.setProperty('kodipersonal.starting_by', 'early')
            home.setProperty('kodipersonal.starting', str(time.time()))
    except Exception:
        pass
straight = False
if 'info=play' in sys.argv[2][1:].split('&'):
    try:
        from xbmcvfs import translatePath
        sys.path.append(translatePath('special://home/addons/service.kodipersonal.setup/resources/lib'))
        import kp_direct
        straight = kp_direct.go(sys.argv)
    except Exception:
        import traceback; xbmc.log('STR '+traceback.format_exc(), xbmc.LOGERROR)
if 'info=seasons' in sys.argv[2] or 'info=episodes' in sys.argv[2]:
    try:
        from xbmcvfs import translatePath
        sys.path.append(translatePath('special://home/addons/service.kodipersonal.setup/resources/lib'))
        import kp_direct
        straight = kp_direct.page(sys.argv)
    except Exception:
        import traceback; xbmc.log('STR '+traceback.format_exc(), xbmc.LOGERROR)
if straight: sys.exit()

if len(sys.argv)<3 or not sys.argv[1].isdigit(): sys.exit()
h=int(sys.argv[1]); q=dict(parse_qsl(sys.argv[2][1:]))
# /t/mood (box.py mood ...): slow | fails | empty | odd, how a bad evening looks
try: MOOD=open('/t/mood').read().split()
except OSError: MOOD=[]
if 'slow' in MOOD: xbmc.sleep(4000)
if 'fails' in MOOD and q.get('info')!='play': xbmcplugin.endOfDirectory(h,succeeded=False); sys.exit()
if 'empty' in MOOD and q.get('info')!='play': xbmcplugin.endOfDirectory(h); sys.exit()
if 'odd' in MOOD:
  T_ODD=['','[B]Brackets[/B] & <b>tags</b>','A title that simply does not know when to stop and goes on and on across the whole of the card and then some more','\u0642\u0635\u0629 \u0627\u0644\u0628\u062d\u0631','\u6d77\u306e\u7269\u8a9e','100% $INFO[System.Time]','Q','L\u2019\u00e9t\u00e9, \u201cencore\u201d','\U0001f30a Tide','..','0','Line\nbreak','  spaced  ','-1']
T=["Low Tide","The Quiet Orbit","Salt Road","Northbound","Paper Moons","Glass Coast","Ember Valley","The Ninth Signal","Harbour Lights","Slow Thunder","A House of Wind","Copper Sky","Last Ferry Home","The Cartographer"]
E=["The Long Way Round","Static","What the Water Kept","Second Light","Open Doors","A Map of Rain","Undertow","The Visitor","Signal Lost","Homecoming","North by Night","Paper Walls","The Crossing","Afterglow"]
if 'odd' in MOOD: T=E=T_ODD
D=['','x '*900,'One line.'] if 'odd' in MOOD else ["A lighthouse keeper finds a boat with no crew and a map drawn in her own hand, and follows it out to sea.","The last crew on a ringed world hears a voice that should be forty years away.","Two sisters drive a truck of salt across a desert that is slowly turning back into a sea."]
tv=q.get('tmdb_type')=='tv'; person=q.get('tmdb_type')=='person'; info=q.get('info',''); ep=info in('trakt_ondeck','trakt_calendar','trakt_nextepisodes') and tv
o=sum(map(ord,sys.argv[2]))%14; today=datetime.date.today()
N=['Mara Lind','Joel Okafor','Ines Carvalho','Tom Reyes','Aya Mori','Lukas Brandt','Sofia Nowak','Amir Haddad','Clara Voss','Ben Achebe','Nora Dahl','Yusuf Demir']
if info=='details' and q.get('query'):  # KEEPTEST
  li=xbmcgui.ListItem(q['query'],path='plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=9005'); v=li.getVideoInfoTag(); v.setTitle(q['query']); v.setMediaType('movie'); v.setPlot(D[0]); v.setYear(2020); li.setProperty('IsPlayable','true'); li.setProperties({'tmdb_id':'9005','tmdb_type':'movie'}); xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=9005',li,False); xbmcplugin.setContent(h,'movies'); xbmcplugin.endOfDirectory(h); sys.exit()
if info=='cast':
  for j,n in enumerate(N):
    li=xbmcgui.ListItem(n,['Captain Ren','The engineer','Dr. Sol','Old Tam','The pilot','Voice','Marshal Ek','Kai','Ada','The boy','Judge Orr','Himself'][j]); li.setArt({'thumb':'/t/art/p%02d.jpg'%j,'poster':'/t/art/p%02d.jpg'%j}); li.setProperties({'tmdb_id':str(j),'tmdb_type':'person'}); xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=person&tmdb_id=%d'%j,li,True)
  xbmcplugin.setContent(h,'actors'); xbmcplugin.endOfDirectory(h); sys.exit()
if info=='seasons' or (info=='details' and tv):
  i=int(q['tmdb_id'])%14
  for s in [1,2,3,4,5,6,0]:
    li=xbmcgui.ListItem('Season %d'%s if s else 'Specials'); v=li.getVideoInfoTag(); v.setTitle(li.getLabel()); v.setMediaType('season'); v.setSeason(s); v.setTvShowTitle(T[i]); v.setPlot(D[i%3]+' '+'Years of quiet have taught her to trust the instruments and nothing else, but the instruments have started to lie. With one storm between her and the truth, she takes an old boat, an older radio and a passenger who says he has made this crossing before. What waits on the other shore is not a place but a promise, and somebody has been keeping it.'); v.setYear(2010+s); v.setPremiered('%d-09-01'%(2010+s)); v.setMpaa('TV-Y7'); v.setRating(7.1)
    li.setProperties({'tmdb_id':q['tmdb_id'],'tmdb_type':'tv','TotalEpisodes':str(8+s),'WatchedEpisodes':'0'}); li.setArt({'poster':'/t/art/p%02d.jpg'%i,'tvshow.poster':'/t/art/p%02d.jpg'%i,'fanart':'/t/art/l%02d.jpg'%i})
    xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_type=tv&tmdb_id=%s&season=%d'%(q['tmdb_id'],s),li,True)
  xbmcplugin.setContent(h,'seasons'); xbmcplugin.endOfDirectory(h); sys.exit()
if info=='episodes':
  q.setdefault('tmdb_id',str(T.index(q['query']) if q.get('query') in T else 0))    # by name, as the real one can
  i=int(q['tmdb_id'])%14; s=int(q['season'])
  for n in range(1,9+s):
    t=E[(n+s)%14]; li=xbmcgui.ListItem('%dx%02d. %s'%(s,n,t)); v=li.getVideoInfoTag(); v.setTitle(t); v.setMediaType('episode'); v.setSeason(s); v.setEpisode(n); v.setTvShowTitle(T[i]); v.setPlot(D[n%3]); v.setDuration(1320); v.setFirstAired('%d-09-%02d'%(2010+s,n)); v.setMpaa('TV-Y7'); v.setYear(2010+s)
    li.setProperties({'tmdb_id':q['tmdb_id'],'tmdb_type':'tv','IsPlayable':'true'}); li.setArt({'thumb':'/t/art/l%02d.jpg'%((n*3+s)%14),'landscape':'/t/art/l%02d.jpg'%((n*3+s)%14),'tvshow.poster':'/t/art/p%02d.jpg'%i,'fanart':'/t/art/l%02d.jpg'%i,'tvshow.clearlogo':'/t/art/logo.png'})
    if n<3: v.setPlaycount(1)
    if n==3: v.setResumePoint(500,1320)
    xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=%s&season=%d&episode=%d'%(q['tmdb_id'],s,n),li,False)
  xbmcplugin.setContent(h,'episodes'); xbmcplugin.endOfDirectory(h); sys.exit()
if info=='play' and q.get('tmdb_id')=='9012':
  xbmc.sleep(3500); xbmcplugin.setResolvedUrl(h,True,xbmcgui.ListItem('Last Ferry Home',path='plugin://plugin.video.jacktook/?action=search&mode=movies&force_select=True&rescrape=True&query=Last Ferry Home&ids=%7B%22tmdb_id%22%3A%20%229012%22%7D')); sys.exit()
if info=='play' and q.get('tmdb_id')=='9010':
  xbmcplugin.setResolvedUrl(h,False,xbmcgui.ListItem()); xbmc.executebuiltin('RunPlugin(plugin://plugin.video.jacktook/?action=eptest&ep=0&os=0&oe=0&slow=3)'); sys.exit()
if info=='play':
  import json; i=int(q['tmdb_id'])-9000; li=xbmcgui.ListItem(T[i%14],path='/t/Second.Film.2018.mkv'); v=li.getVideoInfoTag(); v.setTitle(E[i%14] if tv else T[i%14]); v.setMediaType('episode' if tv else 'movie'); v.setPlot(D[i%3]+' '+'Years of quiet have taught her to trust the instruments and nothing else, but the instruments have started to lie. With one storm between her and the truth, she takes an old boat, an older radio and a passenger who says he has made this crossing before. What waits on the other shore is not a place but a promise, and somebody has been keeping it.')
  if tv: v.setTvShowTitle(T[i%14]); v.setSeason(int(q.get('season',1))); v.setEpisode(int(q.get('episode',1)))
  else: v.setUniqueIDs({'tmdb':q['tmdb_id']},'tmdb')
  li.setArt({'poster':'/t/art/p%02d.jpg'%(i%14),'fanart':'/t/art/l%02d.jpg'%(i%14)})
  xbmcgui.Window(10000).setProperty('script.trakt.ids',json.dumps({'tmdb':q['tmdb_id']})); xbmcplugin.setResolvedUrl(h,True,li); sys.exit()
if info=='videos':
  li=xbmcgui.ListItem('Official Trailer'); xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.youtube/play/?video_id=abcdefghijk',li,False); xbmcplugin.endOfDirectory(h); sys.exit()
if not person:
  for j in range(14):
    i=(o+j*5)%14; t=T[i]; li=xbmcgui.ListItem(t); v=li.getVideoInfoTag(); v.setTitle(E[i] if ep else t); v.setPlot(D[i%3]+' '+'Years of quiet have taught her to trust the instruments and nothing else, but the instruments have started to lie. With one storm between her and the truth, she takes an old boat, an older radio and a passenger who says he has made this crossing before. What waits on the other shore is not a place but a promise, and somebody has been keeping it.'); v.setDuration(6300 if not tv else 3000); v.setRating(7.2+(i%7)/5); v.setMpaa('PG-13'); v.setGenres(['Drama','Mystery'] if i%2 else ['Sci-Fi','Adventure'])
    old=datetime.date(2016+i%10,1+i%12,1+i*2); up=today+datetime.timedelta(days=j-2)
    d=(up if info=='trakt_calendar' else today+datetime.timedelta(days=9*(j+1)) if info=='upcoming' else old).isoformat()
    v.setYear(int(d[:4])); v.setPremiered(d)
    if ep: v.setMediaType('episode'); v.setSeason(1+i%4); v.setEpisode(1+i%9); v.setTvShowTitle(t); v.setFirstAired(d); li.setLabel(E[i])
    else: v.setMediaType('tvshow' if tv else 'movie')
    v.setUniqueIDs({'tmdb':str(9000+i)},'tmdb'); li.setProperties({'tmdb_id':str(9000+i),'tmdb_type':'tv' if tv else 'movie'}); p,l='/t/art/p%02d.jpg'%i,'/t/art/l%02d.jpg'%i
    li.setArt({'poster':p,'fanart':l,'thumb':l if ep else p,'landscape':l})
    if ep or not tv: li.setProperty('IsPlayable','true')
    if info=='trakt_ondeck': v.setResumePoint(1800,6300)
    xbmcplugin.addDirectoryItem(h,'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=%s&tmdb_id=%d'%('play' if ep or not tv else 'details','tv' if tv else 'movie',9000+i),li,tv and not ep)
xbmcplugin.setContent(h,'episodes' if ep else 'tvshows' if tv else 'movies'); xbmcplugin.endOfDirectory(h)
