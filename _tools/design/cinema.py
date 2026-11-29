import sys; sys.argv=['x']
exec(open('mock.py').read().split("# A: Calm hero")[0])
import colorsys
def glow_bg(col,cx=1450,cy=230,r=1150,strength=0.62):
    b=Image.new('RGBA',(W,H),(0,0,0,255))
    g=Image.new('RGBA',(W,H),(0,0,0,0)); gd=ImageDraw.Draw(g)
    steps=60
    for i in range(steps,0,-1):
        rr=r*i/steps; a=int(255*strength*(1-i/steps)**1.6)
        gd.ellipse([cx-rr,cy-rr*0.75,cx+rr,cy+rr*0.75],fill=col+(a,))
    b.alpha_composite(g.filter(ImageFilter.GaussianBlur(60)))
    # second, faint echo bottom-left
    g2=Image.new('RGBA',(W,H),(0,0,0,0)); gd2=ImageDraw.Draw(g2)
    for i in range(40,0,-1):
        rr=700*i/40; a=int(255*0.18*(1-i/40)**1.6)
        gd2.ellipse([200-rr,H+100-rr*0.7,200+rr,H+100+rr*0.7],fill=col+(a,))
    b.alpha_composite(g2.filter(ImageFilter.GaussianBlur(60)))
    return b
def hue(i):
    im=art(64,96,i).convert('RGB').resize((1,1),Image.BOX); c=im.getpixel((0,0))
    h,l,s=colorsys.rgb_to_hls(*[v/255 for v in c]); r,g,b2=colorsys.hls_to_rgb(h,0.45,min(1,s*1.6+0.2))
    return (int(r*255),int(g*255),int(b2*255))
YEL=(245,197,24)
def badges(b,x,y,items,size=28):
    d=BD(b); f=font('s',size); fb=font('b',size-6)
    for kind,val in items:
        if kind=='imdb':
            w=int(d.textlength('IMDb',font=fb))+20; d.rounded_rectangle([x,y,x+w,y+size+10],radius=6,fill=YEL+(255,))
            d.text((x+10,y+(size+10)/2),'IMDb',font=fb,fill=(0,0,0,255),anchor='lm'); x+=w+12
        elif kind=='rt':
            d.ellipse([x,y+3,x+size+4,y+size+7],fill=(250,50,10,255)); x+=size+14
        elif kind=='aud':
            d.rounded_rectangle([x+4,y+6,x+size,y+size+8],radius=4,fill=(250,190,60,255)); d.rectangle([x+4,y+6,x+size,y+14],fill=(230,60,40,255)); x+=size+12
        elif kind=='mc':
            d.rounded_rectangle([x,y,x+size+16,y+size+10],radius=5,fill=(102,204,51,255))
            d.text((x+(size+16)/2,y+(size+10)/2),val,font=fb,fill='white',anchor='mm'); x+=size+30; continue
        elif kind=='trakt':
            d.ellipse([x,y+3,x+size+4,y+size+7],outline=(237,28,36,255),width=4); x+=size+14
        d.text((x,y+(size+10)/2),val,font=f,fill=(255,255,255,235),anchor='lm'); x+=int(d.textlength(val,font=f))+34
    return x
def poster_badge(b,x,y,w,h,val):
    d=BD(b); f=font('b',19); tw=d.textlength(val,font=f)
    d.rounded_rectangle([x+10,y+h-40,x+24+tw,y+h-12],radius=6,fill=YEL+(240,)); d.text((x+17,y+h-26),val,font=f,fill=(0,0,0,255),anchor='lm')
def chips(b,y,items,sel,x=110):
    d=BD(b); f=font('m',25)
    for t in items:
        w=d.textlength(t,font=f)+44; s=(t==sel)
        d.rounded_rectangle([x,y,x+w,y+50],radius=25,fill=(255,255,255,235) if s else (255,255,255,22),outline=None if s else (255,255,255,55),width=2)
        d.text((x+22,y+25),t,font=font('s' if s else 'm',25),fill=(0,0,0,255) if s else (255,255,255,200),anchor='lm'); x+=w+14
def meta(b,ttl,line1,line2=None,plot=None,y=330,ratings=None):
    d=BD(b); d.text((110,y),ttl,font=font('b',84),fill='white')
    d.text((113,y+108),line1,font=font('m',29),fill=(255,255,255,190))
    yy=y+158
    if ratings: badges(b,113,yy-6,ratings,size=26); yy+=56
    if line2: d.text((113,yy),line2,font=font('s',30),fill=(255,255,255,240)); yy+=52
    if plot: d.text((113,yy),plot,font=font('r',27),fill=(255,255,255,140),spacing=10)
def peek(b,txt,y=968):
    BD(b).text((110,y),txt,font=font('m',24),fill=(255,255,255,90))
def screen(active,focus_i,rowname,kind,title,line1,line2=None,plot=None,peektxt='',labels=None,progress=None,extra=None,glow=None,ratings=None,focus_card=True,hdr=None):
    b=glow_bg(glow or hue(focus_i)); header(b,active=active,**(hdr or {}))
    meta(b,title,line1,line2,plot,y=(230 if kind=='poster' else 330),ratings=ratings)
    rowtitle(b,110,650 if kind!='poster' else 610,rowname)
    if kind=='land':
        x=110
        for k in range(5):
            i=focus_i+k
            card(b,x,705,400,225,i,label=(labels[k] if labels else TITLES[i%len(TITLES)]),focus=(k==0 and focus_card),progress=(progress[k] if progress else None)); x+=440
    elif kind=='poster':
        x=110
        for k in range(8):
            i=focus_i+k; card(b,x,665,190,285,i,focus=(k==0 and focus_card),r=12); x+=220
    if extra: extra(b)
    peek(b,peektxt); hints(b,style='none'); return b
def review_line(b,x,y,likes,user,quote):
    d=BD(b); f=font('m',22)
    d.text((x,y),'♥ '+likes+'   '+user,font=f,fill=(255,255,255,130))
    w=d.textlength('♥ '+likes+'   '+user,font=f)+18
    d.text((x+w,y-1),'“'+quote+'”',font=font('r',24),fill=(255,255,255,200))
S=[]
S.append(('For You','Continue where you left off: progress on every card; Up Next and Watchlist below.',
 screen('For You',1,'Continue Watching','land','Quiet Harbor','Series · S2 E5 "The Lighthouse"','Resume · 32 min left',None,'Below:   Up Next   ·   Watchlist',progress=[0.7,0.3,0.55,0.15,0.8])))
S.append(('Discover','What is new and popular: trending movies, trending series, then recommendations from your Trakt history.',
 screen('Discover',2,'Trending Movies','poster','Red Meridian','Movie · 2026 · 2h 08m · Sci-Fi',None,'A cartographer finds a line on the map\nthat no one drew.','Below:   Trending Series   ·   Recommended for You')))
S.append(('Movies','x',
 screen('Movies',3,'Trending','poster','Glass Coast','Movie · 2025 · 1h 54m · Drama · 4K · Atmos',None,'Two sisters return to the house\nthe tide is slowly taking back.','Below:   Sci-Fi   ·   Top Rated',ratings=[('imdb','7.8'),('rt','91%'),('mc','74')],extra=lambda b: review_line(b,113,545,'1.4k','mara_k','The quietest film of the year. The last twenty minutes are perfect.'))))
S.append(('Series','x',
 screen('Series',4,'Trending','poster','The Long Signal','Series · 3 seasons · Sci-Fi · New episode Friday',None,'A deep-space relay starts answering\nmessages that were never sent.','Below:   Sci-Fi and Fantasy   ·   Top Rated',ratings=[('imdb','8.4'),('rt','96%'),('trakt','88%')],extra=lambda b: review_line(b,113,545,'2.1k','orbitlog','Season two is the best sci-fi on TV right now.'))))
yt=['Home','Subscriptions','Watch Later','Playlists','History','Liked']
def yt_extra(b):
    d=BD(b); f=font('b',20)
    for k,(x) in enumerate(range(110,110+5*440,440)):
        dur=['12:41','8:03','24:10','5:55','1:02:33'][k]
        tw=d.textlength(dur,font=f); d.rounded_rectangle([x+400-tw-26,705+225-44,x+400-10,705+225-12],radius=6,fill=(0,0,0,190))
        d.text((x+400-tw-18,705+225-40),dur,font=f,fill='white')
S.append(('YouTube','The whole YouTube add-on: Home (recommended), Subscriptions, Watch Later, Playlists, History, Liked videos, Channels and Search. SponsorBlock skips sponsor segments.',
 screen('YouTube',5,'Home','land','How tides really work','Ocean Explained  ·  1.2M views  ·  3 days ago','▶  Play',None,'Below:   Subscriptions   ·   Watch Later   ·   Playlists   ·   History   ·   Liked   ·   Channels',labels=['','','','',''],extra=yt_extra)))
def tv_extra(b):
    d=BD(b)
    for k,x in enumerate(range(110,110+5*440,440)):
        d.rounded_rectangle([x+16,705+225-18,x+400-16,705+225-12],radius=3,fill=(255,255,255,70))
        d.rounded_rectangle([x+16,705+225-18,x+16+int(368*[0.4,0.7,0.2,0.9,0.55][k]),705+225-12],radius=3,fill=(255,255,255,235))
S.append(('Live TV','Channels from your IPTV playlist with what is on now and next; the full guide opens from here.',
 screen('Live TV',6,'Channels','land','2M Monde','Now  ·  Evening News  ·  20:30 – 21:30','Next  ·  Documentary: The Atlas Range',None,'Below:   Guide   ·   Recordings',labels=['2M Monde','Al Aoula','Medi 1 TV','Arryadia','Chada TV'],extra=tv_extra)))
# Search screen
def search_screen():
    b=glow_bg((60,70,80),strength=0.4); header(b,active=None)
    d=BD(b)
    d.rounded_rectangle([110,180,1810,270],radius=45,fill=(255,255,255,26),outline=(255,255,255,60),width=2)
    d.ellipse([150,205,186,241],outline=(255,255,255,200),width=3); d.line([180,235,194,249],fill=(255,255,255,200),width=3)
    d.text((215,203),'the long',font=font('m',38),fill='white')
    d.text((1790,208),'🎤',font=font('m',30),fill=(255,255,255,0))
    rowtitle(b,110,320,'Series'); x=110
    for k in range(8): card(b,x,372,160,240,k+4,focus=(k==0),r=12); x+=190
    rowtitle(b,110,650,'Movies'); x=110
    for k in range(8): card(b,x,702,160,240,k+1,r=12); x+=190
    hints(b,style='none'); return b
S.append(('Search','One search field (type with Yatse or the phone keyboard mic); results grouped as Series, Movies and People.',search_screen()))
for n,(name,desc,im) in enumerate(S):
    im.convert('RGB').save('cin_%d.jpg'%n,quality=92)
import json; json.dump([(n,d) for n,d,_ in S],open('cin.json','w'))
print('ok',len(S))
