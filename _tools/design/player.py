exec(open('common2.py').read())
def bottom_fade(b,start=560,a=230):
    v=Image.new('RGBA',(W,H),(0,0,0,0)); vd=ImageDraw.Draw(v)
    for y in range(start,H): vd.line([0,y,W,y],fill=(0,0,0,int(a*min(1,(y-start)/(H-start)*1.4))))
    b.alpha_composite(v)
def ctrl_row(b,y,items,focus):
    d=BD(b); x=110
    for i,t in enumerate(items):
        f=font('s',25); w=d.textlength(t,font=f)+48; foc=i==focus
        d.rounded_rectangle([x,y,x+w,y+56],radius=28,fill=(255,255,255,240) if foc else (255,255,255,26),outline=None if foc else (255,255,255,60),width=2)
        d.text((x+w/2,y+28),t,font=f,fill=(0,0,0,255) if foc else (255,255,255,225),anchor='mm'); x+=w+14
def progress(b,y,pos,left,right):
    d=BD(b); d.rounded_rectangle([110,y,1810,y+8],radius=4,fill=(255,255,255,60)); d.rounded_rectangle([110,y,110+int(1700*pos),y+8],radius=4,fill=(255,255,255,240))
    x=110+int(1700*pos); d.ellipse([x-11,y-7,x+11,y+15],fill='white')
    for c in (0.18,0.52,0.81): cx=110+int(1700*c); d.line([cx,y,cx,y+8],fill=(0,0,0,200),width=3)
    d.text((110,y+28),left,font=font('m',25),fill=(255,255,255,200)); d.text((1810,y+28),right,font=font('m',25),fill=(255,255,255,200),anchor='ra')
def osd():
    b=art(1920,1080,1).resize((1920,1080)).convert('RGBA'); bottom_fade(b,520)
    d=BD(b)
    d.text((110,640),'Quiet Harbor',font=font('b',56),fill='white')
    d.text((112,712),'S2 E5  ·  The Lighthouse',font=font('m',28),fill=(255,255,255,190))
    qbadges(b,1810-370,722,['4K','HDR10','Atmos'])
    progress(b,800,0.41,'24:12  /  58:40','Ends at 22:19')
    ctrl_row(b,890,['❚❚  Pause','Subtitles','Audio','Change source','Next episode','■  Stop'],1)
    d.text((W-110,60),'21:40',font=font('m',30),fill=(255,255,255,200),anchor='ra')
    return b
def options():
    b=art(1920,1080,1).resize((1920,1080)).convert('RGBA')
    sh=Image.new('RGBA',(W,H),(0,0,0,120)); b.alpha_composite(sh)
    panel(b,1180,60,1860,900,235); d=BD(b)
    d.text((1225,100),'Subtitles',font=font('b',40),fill='white')
    opts=[('French',True),('English',False),('French + English',False),('Off',False)]; y=170
    for i,(t,sel) in enumerate(opts):
        foc=i==0
        d.rounded_rectangle([1210,y,1830,y+64],radius=14,fill=(255,255,255,34 if foc else 0),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        d.text((1245,y+32),t,font=font('s' if sel else 'm',26),fill='white' if sel else (255,255,255,190),anchor='lm')
        if sel: d.text((1795,y+32),'✓',font=font('b',28),fill=(120,220,150),anchor='rm')
        y+=72
    d.line([1225,y+6,1815,y+6],fill=(255,255,255,40),width=2); y+=24
    rows=[('Remember for this show',True),('Subtitle timing','0.0 s'),('Find more subtitles',''),('',''),('Stop after this episode',False),('Sleep timer','Off')]
    for t,v in rows:
        if not t: d.line([1225,y+6,1815,y+6],fill=(255,255,255,40),width=2); y+=24; continue
        d.text((1245,y+32),t,font=font('m',26),fill=(255,255,255,215),anchor='lm')
        if isinstance(v,bool): toggle(b,1720,y+12,v)
        elif v: d.text((1795,y+32),v+'  ›',font=font('m',24),fill=(255,255,255,170),anchor='rm')
        else: d.text((1795,y+32),'›',font=font('m',24),fill=(255,255,255,170),anchor='rm')
        y+=72
    hints2(b,[('A','Select'),('B','Close')]); return b
def pause():
    b=art(1920,1080,1).resize((1920,1080)).convert('RGBA'); b.alpha_composite(Image.new('RGBA',(W,H),(0,0,0,165))); d=BD(b)
    d.text((110,90),'Paused',font=font('m',28),fill=(255,255,255,160))
    d.text((W-110,70),'21:40',font=font('m',64),fill='white',anchor='ra'); d.text((W-110,150),'18°C  ·  Clear',font=font('m',26),fill=(255,255,255,170),anchor='ra')
    d.text((110,560),'Quiet Harbor',font=font('b',72),fill='white')
    d.text((112,650),'S2 E5  ·  The Lighthouse',font=font('m',30),fill=(255,255,255,190))
    d.text((112,710),'Mira finally climbs the lighthouse her father sealed, and\nfinds the logbook that explains the missing summer.',font=font('r',28),fill=(255,255,255,170),spacing=12)
    progress(b,850,0.41,'34 min left','Ends at 22:19')
    hints2(b,[('A','Resume'),('B','Stop')]); return b
def skip():
    b=art(1920,1080,2).resize((1920,1080)).convert('RGBA'); d=BD(b)
    d.rounded_rectangle([1540,880,1810,950],radius=35,fill=(255,255,255,240)); d.text((1675,915),'Skip intro',font=font('s',28),fill=(0,0,0,255),anchor='mm')
    return b
def subsync():
    b=art(1920,1080,6).resize((1920,1080)).convert('RGBA'); d=BD(b)
    d.rounded_rectangle([760,70,1160,140],radius=35,fill=(14,14,14,220)); d.text((960,105),'◀    Subtitles  +0.5 s    ▶',font=font('m',26),fill='white',anchor='mm')
    for y,t,c in [(880,'Tu savais qu\'il gardait toutes ses lettres ?',(255,255,255)),(935,'You knew he kept all her letters?',(255,232,140))]:
        f=font('s',40)
        for dx,dy in [(-2,0),(2,0),(0,-2),(0,2)]: d.text((960+dx,y+dy),t,font=f,fill=(0,0,0,220),anchor='mm')
        d.text((960,y),t,font=f,fill=c+(255,),anchor='mm')
    return b
for n,f in [('p_osd',osd),('p_options',options),('p_pause',pause),('p_skip',skip),('p_sync',subsync)]: f().convert('RGB').save(n+'.jpg',quality=92)
print('ok')
