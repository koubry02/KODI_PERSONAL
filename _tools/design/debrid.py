exec(open('common2.py').read())
def link():
    b=glow_bg((40,80,140),strength=0.4); d=BD(b)
    d.text((110,110),'Link your debrid account',font=font('b',58),fill='white')
    d.text((112,190),'Once only. Your login stays on this Xbox.',font=font('r',27),fill=(255,255,255,150))
    svc=['Real-Debrid','TorBox','AllDebrid','Premiumize']; y=290
    for i,s in enumerate(svc):
        foc=i==0
        d.rounded_rectangle([110,y,760,y+86],radius=16,fill=(255,255,255,34 if foc else 16),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        d.text((145,y+43),s,font=font('s',29),fill='white',anchor='lm')
        d.text((725,y+43),'Linked' if False else '',font=font('m',22),fill=(120,220,150),anchor='rm'); y+=104
    panel(b,880,270,1810,840,200)
    qr(b,960,350,330)
    d.text((1360,360),'Scan with your phone',font=font('s',32),fill='white')
    d.text((1360,412),'or open real-debrid.com/device\nand enter this code:',font=font('r',25),fill=(255,255,255,160),spacing=10)
    d.text((1360,520),'K7QF-2M',font=font('b',64),fill='white')
    d.text((1360,620),'Waiting for you to approve…',font=font('m',24),fill=(255,255,255,140))
    d.text((960,760),'Add a second service as a backup if you have one.',font=font('r',23),fill=(255,255,255,130))
    hints2(b,[('A','Select'),('B','Back')]); return b
def rules():
    b=glow_bg((70,70,80),strength=0.35); header(b,active=None); d=BD(b)
    d.text((110,140),'Source rules',font=font('b',54),fill='white')
    d.text((112,208),'Options  ›  Sources. Play picks the first source that matches, in this order.',font=font('r',25),fill=(255,255,255,140))
    rows=[('Cached only','Already on your debrid, plays instantly. A cached 1080p beats an uncached 4K',True),
          ('Quality','4K first, then 1080p','4K'),
          ('Picture','HDR10 first. Skips Dolby Vision-only files, which show wrong colours on Xbox','HDR10'),
          ('Sound','Atmos and TrueHD first, then DTS-HD, then Dolby Digital','Atmos'),
          ('Size','4K movies 15 to 80 GB, 1080p movies 4 to 20 GB, episodes 1 to 15 GB','By type'),
          ('When two sources tie','Bigger file first, then more seeds','Bigger'),
          ('Skip CAM and screener copies','',True),
          ('Same release for the next episode','Keeps quality and subtitles in sync while you binge',True),
          ('Services','Real-Debrid, then TorBox as backup','2')]
    setting_rows(b,rows,y=262,focus=0,h=74,gap=80)
    hints2(b,[('A','Change'),('B','Back')]); return b
def loading():
    b=glow_bg(hue(3)); d=BD(b)
    d.text((110,330),'Glass Coast',font=font('b',96),fill='white')
    d.text((114,452),'Movie · 2025 · 1h 54m',font=font('m',30),fill=(255,255,255,180))
    cx,cy=150,640
    for k in range(12):
        a=2*math.pi*k/12; al=int(60+195*(k/11))
        x=cx+30*math.cos(a); y=cy+30*math.sin(a); d.ellipse([x-5,y-5,x+5,y+5],fill=(255,255,255,al))
    d.text((210,612),'Getting it ready',font=font('s',36),fill='white')
    d.text((210,662),'Best match: 4K  ·  HDR10  ·  Atmos  ·  58 GB',font=font('m',26),fill=(255,255,255,170))
    hints2(b,[('B','Cancel'),('X','Choose source')]); return b
def sources():
    b=glow_bg(hue(3),strength=0.45); d=BD(b)
    d.text((110,100),'Choose a source',font=font('b',54),fill='white')
    d.text((112,172),'Glass Coast  ·  12 ready on Real-Debrid',font=font('m',26),fill=(255,255,255,150))
    chips(b,230,['Ready now','4K','1080p','All'],'Ready now')
    rows=[(['4K','HDR10','Atmos'],'BluRay REMUX','58.2 GB','Best match','412'),(['4K','HDR10','TrueHD'],'BluRay','31.4 GB','','1.2k'),(['4K','HDR10','DD+ 5.1'],'WEB-DL','19.8 GB','','3.4k'),
          (['4K','SDR','DD+ 5.1'],'WEB-DL','14.1 GB','','860'),(['1080p','DTS-HD'],'BluRay','12.6 GB','','2.1k'),(['1080p','DD 5.1'],'WEB-DL','4.3 GB','','9.8k')]
    y=320
    for i,(bd,src,sz,tag,sd) in enumerate(rows):
        foc=i==0
        d.rounded_rectangle([110,y,1810,y+92],radius=16,fill=(255,255,255,34 if foc else 16),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        x=qbadges(b,145,y+27,bd)
        d.text((x+20,y+46),src,font=font('m',26),fill=(255,255,255,210),anchor='lm')
        if tag: d.text((1300,y+46),tag,font=font('s',22),fill=(120,220,150),anchor='rm')
        d.text((1480,y+46),sd+' seeds',font=font('m',24),fill=(255,255,255,150),anchor='rm')
        d.text((1650,y+46),sz,font=font('m',25),fill=(255,255,255,170),anchor='rm')
        d.text((1775,y+46),'⚡' if False else 'Ready',font=font('m',22),fill=(120,220,150),anchor='rm'); y+=106
    hints2(b,[('A','Play'),('B','Back')]); return b
for n,f in [('d_link',link),('d_rules',rules),('d_loading',loading),('d_sources',sources)]: f().convert('RGB').save(n+'.jpg',quality=92)
print('ok')
