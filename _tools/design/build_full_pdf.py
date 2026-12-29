exec(open('build_pdf.py').read().split("page(); c.setFillColor(FG); c.setFont('InterSB',52)")[0].replace("kodi_home_design_proposals.pdf","kodi_xbox_screens.pdf").replace("home: design proposals","screens"))
N=[0]
def footer2():
    N[0]+=1; c.setFillColor(DIM); c.setFont('Inter',12); c.drawRightString(W-64,32,'KODI_PERSONAL Xbox  ·  screens  ·  %d'%N[0])
def shot(name,path,desc):
    page(); title(name); h=img('/tmp/design/'+path,64,H-112,1152*0.86)
    c.setFillColor(DIM); c.setFont('Inter',16); yy=H-122-h
    for ln in simpleSplit(desc,'Inter',16,820): c.drawString(64,yy-4,ln); yy-=22
    footer2(); c.showPage()
def section(n,t,sub):
    page(); c.setFillColor(ACC); c.setFont('InterSB',20); c.drawString(64,H/2+60,n)
    c.setFillColor(FG); c.setFont('InterSB',56); c.drawString(64,H/2-10,t)
    c.setFillColor(DIM); c.setFont('Inter',22); c.drawString(64,H/2-56,sub); footer2(); c.showPage()
page(); c.setFillColor(FG); c.setFont('InterSB',52); c.drawString(64,H-200,'Kodi on Xbox, screen by screen')
c.setFillColor(DIM); c.setFont('Inter',22); c.drawString(64,H-240,'Cinema layout: black, with a soft glow in the colour of the selected poster')
lines(64,H-320,['Same layout on every tab: the selected title large on the left, one row of cards at the bottom.',
 'Play goes straight to the best source on your debrid. No torrent lists unless you ask for one.',
 'Series and YouTube play on by themselves, each with its own switch.',
 'Button hints without a pill, hidden after 8 seconds. French and English subtitles.'],size=20,width=1000)
footer2(); c.showPage()
shot('Top bar','topbar_spec.jpg','Same on every tab. Left: the tabs, the current one underlined. Right: what is playing (only when something is), search, Aerial, Settings, then the clock and tonight\'s weather. Press up from any row to reach the tabs.')
page(); title('Controller and remote','Same buttons on the Xbox controller and the media remote. Full table in docs/ai/CONTROLS.md.')
cols=[('Browsing',[('OK / A','Open'),('B / Back','Back; first row: For You'),('X','Options for this item'),('Y','Search this tab (Now playing if something plays)'),('View','Start Aerial'),('Menu','Options'),('Play/Pause','Play this title now'),('Rewind / FF','Page along the row'),('Channel up / down','Previous / next row'),('View (while playing)','Stop background play')]),
 ('Watching',[('OK / A','Show controls'),('Play/Pause','Pause'),('Left / Right','10 s back / forward'),('Up / Down','Chapter or big step'),('Rewind / FF','10 s back / 30 s forward'),('Channel up / down','Next / previous episode'),('X','Subtitles and more'),('Y','Skip intro, Play next, or info'),('B / Back','Stop'),('View','Mini player')]),
 ('Live TV',[('Up / Down','Change channel'),('Channel up / down','Change channel'),('OK / A','Channel list'),('Left','Groups'),('Right','Guide'),('Y','Last channel'),('X','Remind, favourite, record'),('Play/Pause','Pause (timeshift)'),('B / Back','Stop'),('View','Mini player'),('In guide: Y','Jump to now')])]
x=64
for head,rows in cols:
    c.setFillColor(ACC); c.setFont('InterSB',20); c.drawString(x,H-180,head); yy=H-220
    for k,v in rows:
        c.setFillColor(FG); c.setFont('InterSB',14); c.drawString(x,yy,k)
        c.setFillColor(DIM); c.setFont('Inter',14)
        for j,ln in enumerate(simpleSplit(v,'Inter',14,350-140)): c.drawString(x+140,yy-j*18,ln)
        yy-=max(1,len(simpleSplit(v,'Inter',14,210)))*18+16
    x+=390
c.setFillColor(DIM); c.setFont('Inter',14); c.drawString(64,90,'Xbox button, volume and mute stay with the Xbox and the TV. LB, RB and the triggers do not reach Kodi on Xbox.')
footer2(); c.showPage()
section('1','Browse','Home, discovery, details and reviews')
shot('For You','cin_0.jpg','Continue where you left off, with progress on every card. Up Next and Watchlist below.')
shot('This week','q_week.jpg','New episodes of the shows you follow, by day, from Trakt. A row on For You.')
shot('New episode notice','q_toast.jpg','When Kodi starts and a show you watch has a new episode, a small notice appears for a few seconds.')
shot('Aerial button','aerial_button.jpg','Next to search on every tab. Starts Aerial right away, for when you want it as ambient TV. Any button brings you back.')
shot('Aerial running','aerial_running.jpg','Aerial videos with the place name, time and weather. It also starts by itself when the Xbox sits idle.')
shot('Discover by genre','smart_discover.jpg','Genre chips on top. IMDb score on every card and the most liked review on the selected title. Below: Because you watched, Trending, Hidden gems.')
shot('Surprise me','q_surprise.jpg','The last chip picks something you have not watched, IMDb 7 or higher, in the genre you are on. Y gives another one.')
shot('Movies','cin_2.jpg','The most liked review shows under the selected title as you move along the row. Rows: Trending, Sci-Fi, Top Rated.')
shot('Series','cin_3.jpg','Trending, Sci-Fi and Fantasy, Top Rated. Seasons and episodes open from the details page.')
shot('Details page','smart_details.jpg','The trailer plays muted behind the page after a moment. IMDb, Rotten Tomatoes, Metacritic and Trakt scores. Top reviews right under the buttons.')
shot('Reviews','smart_reviews.jpg','All reviews, by most liked, newest or highest rated, plus TMDb critic reviews. Spoilers stay hidden until you press A.')
shot('Actor page','q_person.jpg','Select anyone in the cast to see everything they are in, best rated first, with what you have not watched one press away.')
section('2','Play','Debrid, sources and the player')
shot('Link your debrid','d_link.jpg','First run only. Scan the code with your phone and approve. A second service can be added as a backup.')
shot('Source rules','d_rules.jpg','Play follows these rules on its own, in this order. Size has a minimum, to skip poor re-encodes, and a maximum, so huge files do not stall. You set them once under Options.')
shot('Getting it ready','d_loading.jpg','What you see after pressing Play, usually for a few seconds. X opens the full source list instead.')
shot('Choose a source','d_sources.jpg','Only when you ask for it: hold A on Play, or Change source in the player. Ready sources first, best match on top, with size and seeds on every line.')
shot('Player','p_osd.jpg','Nothing on screen while watching. Press A for this: progress with chapters, when it ends, what is playing, and one row of buttons. B stops; View shrinks it to the mini player.')
shot('Subtitles and more','p_options.jpg','French or English, or both at once. Remembered per show. Stop after this episode and the sleep timer live here too.')
shot('Pause screen','p_pause.jpg','A few seconds after pausing: title, episode plot, time left, when it ends and the clock.')
shot('Skip intro','p_skip.jpg','Appears during the intro. Once you skip it, later episodes of the same show remember where the intro ends.')
shot('Subtitle timing and dual subtitles','p_sync.jpg','Left and right nudge subtitles that are out of sync. With French + English on, both show at once.')
shot('Auto next episode','next_episode.jpg','When the credits start, the next episode counts down and plays. Its source is found while you watch, so it starts instantly. "Still watching?" after 3 in a row.')
shot('Keep watching while you browse','bg_mini.jpg','View during playback shrinks the video into this corner, where it covers no rows. The button bar changes while it plays: Y goes back to it, View stops it. Movies and series can pause instead, with a switch.')
shot('Stopping background play','bg_mini_focus.jpg','Press View anywhere, as the button bar says, or move up to the mini player and press Stop. Starting something else also stops it. Your place is saved, so stopping never loses it.')
shot('After stopping','bg_stopped.jpg','A short notice confirms it and says where to pick it up again, and the button bar goes back to normal. Sleep timer and Stop after this episode also end background play.')
section('3','YouTube','Your account, autoplay, listening and search')
shot('YouTube','cin_4.jpg','Home, Subscriptions, Watch Later, Playlists, History, Liked, Channels and Search.')
shot('YouTube autoplay','next_youtube.jpg','When a video ends, a related video counts down and plays. A plays now, B cancels.')
shot('Listen, play next, add to queue','bg_ctx.jpg','X on any video. Listen plays audio only; Play next and Add to queue build a queue that autoplay follows.')
shot('Listen mode','bg_listen.jpg','Now playing with the queue beside it. B goes back to browsing and the audio keeps playing; View stops it. Screen off blacks out the picture.')
shot('Screen off','bg_dim.jpg','Black screen with a faint clock that slowly moves, kind to OLED. The soundbar keeps playing because the TV stays on. Any button wakes it; View stops it. Audio stops by itself when the queue ends.')
shot('Listening while you browse','bg_pill.jpg','Listen mode keeps playing on any tab. The top bar shows what is playing; Y opens it, View stops it.')
shot('Search inside YouTube','search_youtube.jpg','Search from the YouTube tab stays in YouTube, with Videos, Channels, Playlists and Live. Everywhere switches to global search.')
section('4','Live TV','TiviMate style')
shot('Live TV: channels','tv_channels.jpg','Groups, numbered channels with logos, what is on now with progress, live preview with next and catch-up. Y flips back to the last channel.')
shot('Live TV: guide','tv_guide.jpg','Full guide with a red now line. X sets a reminder; you get a message before it starts. Y jumps back to now.')
section('5','Search and comfort','Search everywhere, switches and extras')
shot('Search everywhere','search_global.jpg','From For You or Discover, search covers everything. Filters narrow it to Movies, Series, YouTube, Live TV or People.')
shot('Playback switches','playback_settings.jpg','Auto next episode and YouTube autoplay each have their own switch, plus countdown length and the "Still watching?" limit.')
shot('Phone remote','q_phone.jpg','Pair Kore once with the code, then type searches or use the mic from your phone.')
shot('Your year','q_year.jpg','Your Trakt year: hours watched, top genre, most watched shows and your longest binge.')
page(); title('Before I build it')
lines(64,H-170,['The rows, tabs, button hints, player screens and switches are fully in the build\'s control.',
 'The poster-colour glow needs each poster\'s colour, which may not work on Kodi for Xbox. I will test it first; the fallback is a glow coloured by genre.',
 'Cached comes first: a cached source always beats an uncached one, and auto-play only starts a cached source (with none, the list opens). Then quality, HDR10 (DV-only skipped), Atmos, size by type, CAM skipped, same release for the next episode, Real-Debrid then TorBox, and bigger file then more seeds on ties.',
 'Kodi on Xbox plays the HDR10 version of Dolby Vision files. Files that are Dolby Vision only show wrong colours, so the rules skip them.',
 'Skip intro, dual subtitles and the YouTube date and length filters need testing on the Xbox; anything that does not work reliably gets dropped rather than half-working.',
 'Scores need a free OMDb key, entered once on the Xbox. It never goes into the public repo.',
 'Background play works inside Kodi only. On the Xbox Home screen, Kodi pauses and resumes exactly where it left off when you come back; the build cannot change that.',
 'Mockups use placeholder art and invented titles; the real screens show your posters.'],size=18,width=1120)
footer2(); c.showPage(); c.save(); print('ok',N[0])
