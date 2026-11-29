exec(open('nextup.py').read().split("for n,f in [")[0])
def sbar(b,txt,scope):
    d=BD(b)
    d.rounded_rectangle([110,150,1810,230],radius=40,fill=(255,255,255,26),outline=(255,255,255,60),width=2)
    d.ellipse([150,172,182,204],outline=(255,255,255,200),width=3); d.line([177,199,190,212],fill=(255,255,255,200),width=3)
    d.text((210,170),txt,font=font('m',36),fill='white')
    d.text((1770,190),scope,font=font('m',24),fill=(255,255,255,140),anchor='rm')
def global_search():
    b=glow_bg((60,70,80),strength=0.4); header(b,active='For You'); sbar(b,'the long','Searching everywhere')
    chips(b,252,['All','Movies','Series','YouTube','Live TV','People'],'All')
    rowtitle(b,110,330,'Series'); x=110
    for k in range(10): card(b,x,372,130,195,k+4,focus=(k==0),r=12); poster_badge(b,x,372,130,195,SC[k%8]); x+=154
    rowtitle(b,110,592,'Movies'); x=110
    for k in range(10): card(b,x,634,130,195,k+1,r=12); poster_badge(b,x,634,130,195,SC[(k+3)%8]); x+=154
    peek(b,'Below:   YouTube   ·   Live TV   ·   People',y=870)
    hints(b,style='none'); return b
def yt_search():
    b=glow_bg(hue(5),strength=0.45); header(b,active='YouTube'); sbar(b,'ocean tides','Searching in YouTube')
    chips(b,252,['Everywhere'],None)
    BD(b).line([300,260,300,294],fill=(255,255,255,60),width=2)
    chips(b,252,['Videos','Channels','Playlists','Live'],'Videos',x=320)
    d=BD(b); chips(b,252,['Any time','This week','Under 20 min','Over 20 min'],'This week',x=1040)
    x=110; y=340
    meta=[('How tides really work','Ocean Explained  ·  1.2M views  ·  3 days ago','12:41'),('The moon and the sea','Ocean Explained  ·  640K views  ·  5 days ago','14:02'),('King tides explained','Coastline  ·  210K views  ·  2 days ago','9:18'),
          ('Why the Bay of Fundy is so extreme','Geo Notes  ·  2.4M views  ·  6 days ago','18:55'),('Tide pools at night','Shorelines  ·  88K views  ·  1 day ago','7:30'),('Living with 12 m tides','Coastline  ·  430K views  ·  4 days ago','16:12')]
    for k,(t,m,dur) in enumerate(meta):
        cx=110+(k%3)*575; cy=330+(k//3)*335
        card(b,cx,cy,545,226,k+2,focus=(k==0),r=12)
        f=font('b',20); tw=d.textlength(dur,font=f); d.rounded_rectangle([cx+545-tw-26,cy+226-44,cx+545-10,cy+226-12],radius=6,fill=(0,0,0,190)); d.text((cx+545-tw-18,cy+226-40),dur,font=f,fill='white')
        d.text((cx,cy+238),t,font=font('s',25),fill='white'); d.text((cx,cy+272),m,font=font('r',21),fill=(255,255,255,140))
    hints(b,style='none'); return b
global_search().convert('RGB').save('search_global.jpg',quality=92); yt_search().convert('RGB').save('search_youtube.jpg',quality=92); print('ok')
