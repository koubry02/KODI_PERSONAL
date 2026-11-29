exec(open('smart.py').read().split("discover().convert")[0])
def frame(i):
    b=art(1920,1080,i).resize((1920,1080)).convert('RGBA')
    v=Image.new('RGBA',(W,H),(0,0,0,0)); vd=ImageDraw.Draw(v)
    for y in range(600,H): vd.line([0,y,W,y],fill=(0,0,0,int(200*min(1,(y-600)/300))))
    b.alpha_composite(v); return b
def upcard(b,thumb_i,kicker,title,sub,secs,frac,land=True):
    d=BD(b); x0,y0,x1,y1=1080,690,1830,960
    d.rounded_rectangle([x0,y0,x1,y1],radius=20,fill=(12,12,12,225),outline=(255,255,255,40),width=2)
    t=rounded(art(300,169,thumb_i).resize((300,169)),12); b.alpha_composite(t,(x0+26,y0+26))
    d.text((x0+350,y0+30),kicker,font=font('m',22),fill=(255,255,255,150))
    d.text((x0+350,y0+64),title,font=font('s',30),fill='white')
    d.text((x0+350,y0+108),sub,font=font('r',23),fill=(255,255,255,150))
    d.text((x0+350,y0+150),'Playing in %d s'%secs,font=font('m',23),fill=(255,255,255,210))
    d.rounded_rectangle([x0+26,y0+212,x1-26,y0+218],radius=3,fill=(255,255,255,45)); d.rounded_rectangle([x0+26,y0+212,x0+26+int((x1-x0-52)*frac),y0+218],radius=3,fill=(255,255,255,235))
    gl=Image.open('/home/claude/kodi_personal/src/service.kodipersonal.setup/resources/hints/a.png').convert('RGBA').resize((30,30))
    gb=Image.open('/home/claude/kodi_personal/src/service.kodipersonal.setup/resources/hints/b.png').convert('RGBA').resize((30,30))
    b.alpha_composite(gl,(x0+26,y0+228)); d.text((x0+64,y0+243),'Play now',font=font('m',22),fill=(255,255,255,220),anchor='lm')
    b.alpha_composite(gb,(x0+200,y0+228)); d.text((x0+238,y0+243),'Cancel',font=font('m',22),fill=(255,255,255,220),anchor='lm')
def osd(b,title,pos):
    d=BD(b); d.text((90,860),title,font=font('s',32),fill='white')
    d.rounded_rectangle([90,920,1010,926],radius=3,fill=(255,255,255,60)); d.rounded_rectangle([90,920,90+int(920*pos),926],radius=3,fill=(255,255,255,235))
def ep():
    b=frame(4); osd(b,'Quiet Harbor  ·  S2 E5  ·  The Lighthouse',0.97)
    upcard(b,5,'Next episode','S2 E6  ·  The Tide Line','Source ready  ·  4K  ·  Atmos',8,0.2); return b
def yt():
    b=frame(5); osd(b,'How tides really work  ·  Ocean Explained',1.0)
    upcard(b,6,'Up next on YouTube','The moon and the sea','Ocean Explained  ·  14:02',8,0.2); return b
def settings():
    b=glow_bg((70,70,80),strength=0.35); header(b,active=None); d=BD(b)
    d.text((110,160),'Playback',font=font('b',54),fill='white')
    d.text((112,232),'Options  ›  Playback. Each switch works on its own.',font=font('r',25),fill=(255,255,255,140))
    rows=[('Auto next episode','Series play on to the next episode',True,None),
          ('Countdown before next episode','When the credits start',None,'10 s'),
          ('Ask "Still watching?"','After this many episodes in a row',None,'3'),
          ('Get the next episode ready early','Next source is found while you watch, so it starts instantly',True,None),
          ('YouTube autoplay','Plays a related video when one ends',True,None),
          ('YouTube countdown','Before the next video',None,'8 s')]
    y=300
    for i,(t,s,tog,val) in enumerate(rows):
        foc=(i==4)
        d.rounded_rectangle([110,y,1810,y+104],radius=16,fill=(255,255,255,34 if foc else 16),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        d.text((145,y+20),t,font=font('s',28),fill='white'); d.text((145,y+60),s,font=font('r',22),fill=(255,255,255,140))
        if tog is not None:
            d.rounded_rectangle([1680,y+32,1770,y+72],radius=20,fill=(70,190,110,255) if tog else (255,255,255,50))
            cx=1750 if tog else 1700; d.ellipse([cx-16,y+36,cx+16,y+68],fill='white')
        else: d.text((1770,y+52),val+'   ›',font=font('m',26),fill=(255,255,255,200),anchor='rm')
        y+=118
    hints(b,style='none'); return b
def search():
    b=glow_bg((60,70,80),strength=0.4); header(b,active=None); d=BD(b)
    d.rounded_rectangle([110,150,1810,230],radius=40,fill=(255,255,255,26),outline=(255,255,255,60),width=2)
    d.ellipse([150,172,182,204],outline=(255,255,255,200),width=3); d.line([177,199,190,212],fill=(255,255,255,200),width=3)
    d.text((210,170),'the long',font=font('m',36),fill='white')
    rowtitle(b,110,255,'Series'); x=110
    for k in range(10): card(b,x,296,130,195,k+4,focus=(k==0),r=12); poster_badge(b,x,296,130,195,SC[k%8]); x+=154
    rowtitle(b,110,515,'Movies'); x=110
    for k in range(10): card(b,x,556,130,195,k+1,r=12); poster_badge(b,x,556,130,195,SC[(k+3)%8]); x+=154
    rowtitle(b,110,775,'YouTube'); x=110
    for k in range(7): card(b,x,818,231,130,k+2,r=10); x+=255
    hints(b,style='none'); return b
for n,f in [('next_episode',ep),('next_youtube',yt),('playback_settings',settings),('search_yt',search)]:
    f().convert('RGB').save(n+'.jpg',quality=92)
print('ok')
