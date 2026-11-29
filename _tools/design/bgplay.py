exec(open('player.py').read().split("for n,f in [")[0])
def mini():
    b=Image.open('cin_0.jpg').convert('RGBA'); d=BD(b)
    x0,y0,w,h=1330,150,480,270
    sh=Image.new('RGBA',(w+80,h+80),(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle([40,50,w+40,h+50],radius=16,fill=(0,0,0,170)); b.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)),(x0-40,y0-40))
    v=rounded(art(w,h,3).resize((w,h)),16); b.alpha_composite(v,(x0,y0))
    d.rounded_rectangle([x0,y0+h-6,x0+w,y0+h],radius=3,fill=(255,255,255,60)); d.rounded_rectangle([x0,y0+h-6,x0+int(w*0.41),y0+h],radius=3,fill=(255,255,255,235))
    d.text((x0,y0+h+18),'Glass Coast',font=font('s',26),fill='white'); d.text((x0+w,y0+h+20),'Ends at 23:31',font=font('m',22),fill=(255,255,255,150),anchor='ra')
    bar(b,BG_BAR); return b
def bar(b,items):
    BD(b).rectangle([0,H-82,W,H],fill=(0,0,0,255)); hints2(b,items)
BG_BAR=[('A','Select'),('B','Back'),('X','Options'),('Y','Now playing'),('B','Hold to stop')]
def mini_focus():
    b=screen('For You',1,'Continue Watching','land','Quiet Harbor','Series · S2 E5 "The Lighthouse"','Resume · 32 min left',None,'Below:   Up Next   ·   Watchlist',progress=[0.7,0.3,0.55,0.15,0.8],focus_card=False); d=BD(b)
    x0,y0,w,h=1330,150,480,270
    sh=Image.new('RGBA',(w+80,h+80),(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle([40,50,w+40,h+50],radius=16,fill=(0,0,0,170)); b.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)),(x0-40,y0-40))
    v=rounded(art(w,h,3).resize((w,h)),16); b.alpha_composite(v,(x0,y0)); d.rounded_rectangle([x0-5,y0-5,x0+w+4,y0+h+4],radius=20,outline=(255,255,255,255),width=4)
    d.rounded_rectangle([x0,y0+h-6,x0+w,y0+h],radius=3,fill=(255,255,255,60)); d.rounded_rectangle([x0,y0+h-6,x0+int(w*0.41),y0+h],radius=3,fill=(255,255,255,235))
    d.text((x0,y0+h+18),'Glass Coast',font=font('s',26),fill='white'); d.text((x0+w,y0+h+20),'Ends at 23:31',font=font('m',22),fill=(255,255,255,150),anchor='ra')
    bx=x0
    for i,t in enumerate(['Full screen','❚❚  Pause','■  Stop']):
        f=font('s',23); bw=d.textlength(t,font=f)+40; foc=i==2
        d.rounded_rectangle([bx,y0+h+62,bx+bw,y0+h+112],radius=25,fill=(255,255,255,240) if foc else (255,255,255,26),outline=None if foc else (255,255,255,60),width=2)
        d.text((bx+bw/2,y0+h+87),t,font=f,fill=(0,0,0,255) if foc else (255,255,255,225),anchor='mm'); bx+=bw+12
    bar(b,[('A','Select'),('Y','Full screen'),('B','Back'),('B','Hold to stop')]); return b
def pill():
    b=screen('Movies',3,'Trending','poster','Glass Coast','Movie · 2025 · 1h 54m · Drama · 4K · Atmos',None,'Two sisters return to the house\nthe tide is slowly taking back.','',ratings=[('imdb','7.8'),('rt','91%'),('mc','74')],hdr={'now_playing':'How tides really work'})
    bar(b,BG_BAR); return b
def stopped():
    b=Image.open('cin_0.jpg').convert('RGBA'); panel(b,1330,130,1810,270,235); d=BD(b)
    d.text((1360,155),'Stopped',font=font('s',28),fill='white')
    d.text((1360,198),'Glass Coast is in Continue Watching,\nat 47:10.',font=font('r',22),fill=(255,255,255,170),spacing=8)
    return b
def listen():
    b=glow_bg(hue(5),strength=0.5); header(b,active='YouTube'); d=BD(b)
    t=rounded(art(640,360,5).resize((640,360)),18); b.alpha_composite(t,(110,190))
    d.text((110,580),'How tides really work',font=font('b',46),fill='white')
    d.text((112,642),'Ocean Explained',font=font('m',27),fill=(255,255,255,170))
    d.rounded_rectangle([110,712,750,718],radius=3,fill=(255,255,255,60)); d.rounded_rectangle([110,712,110+int(640*0.36),718],radius=3,fill=(255,255,255,240)); d.ellipse([110+int(640*0.36)-10,705,110+int(640*0.36)+10,725],fill='white')
    d.text((110,734),'4:33',font=font('m',23),fill=(255,255,255,190)); d.text((750,734),'12:41',font=font('m',23),fill=(255,255,255,190),anchor='ra')
    bx=110
    for i,tx in enumerate(['❚❚  Pause','Watch video','Screen off']):
        w=d.textlength(tx,font=font('s',25))+48; foc=i==0
        d.rounded_rectangle([bx,800,bx+w,856],radius=28,fill=(255,255,255,240) if foc else (255,255,255,26),outline=None if foc else (255,255,255,60),width=2)
        d.text((bx+w/2,828),tx,font=font('s',25),fill=(0,0,0,255) if foc else (255,255,255,225),anchor='mm'); bx+=w+14
    d.text((900,190),'Up next',font=font('s',30),fill='white'); d.text((1810,195),'Autoplay on',font=font('m',22),fill=(120,220,150),anchor='ra')
    q=[('The moon and the sea','Ocean Explained · 14:02'),('King tides explained','Coastline · 9:18'),('Why the Bay of Fundy is so extreme','Geo Notes · 18:55'),('Tide pools at night','Shorelines · 7:30'),('Living with 12 m tides','Coastline · 16:12')]
    y=250
    for i,(tt,m) in enumerate(q):
        th=rounded(art(176,99,i+6).resize((176,99)),10); b.alpha_composite(th,(900,y))
        d.text((1100,y+18),tt,font=font('s',25),fill='white'); d.text((1100,y+56),m,font=font('r',22),fill=(255,255,255,140)); y+=124
    hints2(b,[('A','Select'),('X','Queue'),('Y','Watch video'),('B','Back, keeps playing'),('B','Hold to stop')]); return b
def dim():
    b=Image.new('RGBA',(W,H),(0,0,0,255)); d=BD(b)
    d.text((1240,700),'21:40',font=font('m',60),fill=(255,255,255,70))
    d.text((1242,780),'How tides really work  ·  Ocean Explained',font=font('r',24),fill=(255,255,255,55))
    d.rounded_rectangle([1242,822,1700,826],radius=2,fill=(255,255,255,25)); d.rounded_rectangle([1242,822,1242+int(458*0.36),826],radius=2,fill=(255,255,255,70))
    return b
def ctx():
    b=Image.open('cin_4.jpg').convert('RGBA'); b.alpha_composite(Image.new('RGBA',(W,H),(0,0,0,150))); BD(b).rectangle([0,H-110,W,H],fill=(0,0,0,255))
    panel(b,640,250,1280,800,240); d=BD(b)
    d.text((680,285),'How tides really work',font=font('s',30),fill='white')
    opts=['Play','Listen (audio only)','Play next','Add to queue','Save to Watch Later','Go to channel']; y=345
    for i,o in enumerate(opts):
        foc=i==1
        d.rounded_rectangle([665,y,1255,y+62],radius=14,fill=(255,255,255,34 if foc else 0),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        d.text((700,y+31),o,font=font('m',26),fill='white' if foc else (255,255,255,200),anchor='lm'); y+=70
    hints2(b,[('A','Select'),('B','Close')]); return b
for n,f in [('bg_pill',pill),('bg_mini_focus',mini_focus),('bg_stopped',stopped),('bg_mini',mini),('bg_listen',listen),('bg_dim',dim),('bg_ctx',ctx)]: f().convert('RGB').save(n+'.jpg',quality=92)
print('ok')
