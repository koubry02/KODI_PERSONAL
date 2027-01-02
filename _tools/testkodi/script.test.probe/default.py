import sys, xbmc, json
args = sys.argv[1:]
out = {}
for a in args:
    if a.startswith('run:'):
        xbmc.executebuiltin(a[4:]); out[a] = 'ran'
    elif a.startswith('bool:'):
        out[a] = xbmc.getCondVisibility(a[5:])
    elif a.startswith('label:'):
        out[a] = xbmc.getInfoLabel(a[6:])
with open('/t/probe.json', 'w') as fh:
    json.dump(out, fh)

import xbmcgui
for a in args:
    if a.startswith('play:'):
        li=xbmcgui.ListItem('Night Road'); t=li.getVideoInfoTag(); t.setMediaType('movie'); t.setTitle('Night Road'); t.setYear(2017); t.setDirectors(['Some Director']); t.setPlot('In the near future, a tired driver cares for an ailing friend in a hideout near the border, until a stranger brings trouble to the door.')
        li.setArt({'fanart':'/t/fan.jpg','poster':'/t/fan.jpg','thumb':'/t/fan.jpg'}); xbmc.Player().play(a[5:],li)
for a in args:
    if a == 'ask': xbmcgui.Dialog().yesno('Still in cinemas', 'Night Road has no digital or Blu-ray release yet.[CR]Links found now are usually camera recordings or fakes.', nolabel='Cancel', yeslabel='Search anyway')
    if a == 'cover':
        import time
        h=xbmcgui.Window(10000); h.setProperty('kodipersonal.starting_title','Night Road'); h.setProperty('kodipersonal.starting_scope','1'); h.setProperty('kodipersonal.starting',str(time.time())); xbmc.sleep(1500)
        for n in range(3):
            d=xbmcgui.DialogProgress(); d.create('Searching','Step %d'%n); xbmc.sleep(1200); d.close(); xbmc.sleep(250)
        xbmc.Player().play('/t/Test.Film.2017.BDREMUX.2160p.mkv')
        for k in('starting_scope','starting','starting_title'): h.clearProperty('kodipersonal.'+k)
import sys as _s
for a in _s.argv[1:]:
    if a.startswith('win:'):
        import xbmcgui, xbmc, threading
        art='/t/art/'
        class W(xbmcgui.WindowXMLDialog):
            def onInit(self):
                for k,v in {'info.fanart':art+'p3.png','info.poster':art+'p10.png','info.overview':'In the near future, a tired driver cares for an ailing friend in a hideout near the border.','skip_label':'Skip intro','next.poster':art+'p10.png','next.title':'A House of Wind','next.episode_label':'S3 E3','next.episode_name':'The Long Way Round','timer_label':'Starts in 8 seconds','instant_close':'false'}.items(): self.setProperty(k,v)
                n=a[4:]
                if 'source' in n:
                    if 'pack' not in n:
                        l=self.getControl(1300)
                        for q in ('[B]4k[/B] (12)','[B]1080p[/B] (31)','[B]720p[/B] (4)','[B]N/A[/B] (0)'): l.addItem(xbmcgui.ListItem(q))
                    l=self.getControl(1000)
                    for i in range(9):
                        it=xbmcgui.ListItem('x')
                        for k,v in {'quality':'[B]4k[/B]' if i<4 else '[B]1080p[/B]','display_title':'Night Road','title':'Night Road','hdr_info':'HDR10  Atmos  TrueHD 7.1  HEVC','fullLanguages':'English, French','size':'%d.4 GB'%(60-i*6),'provider':'Real-Debrid','indexer':'Stremio','status':'[B]Ready[/B]' if i<6 else 'Not ready yet','seeders':'48'}.items(): it.setProperty(k,v)
                        l.addItem(it)
                    self.setFocusId(1000)
                if 'filter' in n:
                    for q in ('Filter by Quality','Filter by Provider','Filter by Source','Filter by Language','Filter by Group','Filter by Torrents','Filter by Debrid','Reset Filter'): self.getControl(2000).addItem(q)
                if 'resume' in n:
                    self.getControl(1002).setLabel('Resume at 42%'); self.getControl(1003).setLabel('Start again')
                if 'playing' in n: self.getControl(3014).setPercent(40)
        import xbmcaddon
        W('jacktook_'+a[4:]+'.xml', xbmcaddon.Addon('script.test.probe').getAddonInfo('path'),'Default','1080i').doModal()
