exec(open('common2.py').read())
def week():
    b=screen('For You',4,'This week','land','The Long Signal','Series · S3 E4 "Relay"','New episode  ·  Friday 03:00',None,'Below:   Continue Watching   ·   Up Next   ·   Watchlist',labels=['Fri  ·  The Long Signal','Sat  ·  Northfall','Sun  ·  Paper Moons','Mon  ·  Low Tide','Wed  ·  Kestrel'])
    return b
def toast():
    b=Image.open('cin_0.jpg').convert('RGBA'); panel(b,1300,130,1810,300,235); d=BD(b)
    t=rounded(art(150,84,4).resize((150,84)),10); b.alpha_composite(t,(1330,160))
    d.text((1505,158),'New episode',font=font('m',22),fill=(120,220,150))
    d.text((1505,190),'The Long Signal',font=font('s',28),fill='white')
    d.text((1505,230),'S3 E4  ·  out now',font=font('r',22),fill=(255,255,255,160))
    return b
def surprise():
    b=Image.open('smart_discover.jpg').convert('RGBA'); b.alpha_composite(Image.new('RGBA',(W,H),(0,0,0,190))); BD(b).rectangle([0,H-110,W,H],fill=(0,0,0,255))
    panel(b,460,170,1460,880,240); d=BD(b)
    card(b,510,230,300,450,6,r=14); poster_badge(b,510,230,300,450,'8.0')
    d.text((860,236),'Tonight, try',font=font('m',26),fill=(255,255,255,150))
    d.text((860,276),'Paper Moons',font=font('b',52),fill='white')
    d.text((862,350),'Movie · 2024 · 1h 47m · Sci-Fi',font=font('m',25),fill=(255,255,255,180))
    badges(b,862,395,[('imdb','8.0'),('rt','94%')],size=24)
    d.text((862,455),'Two astronomers on opposite sides of the\nworld see the same impossible light.',font=font('r',24),fill=(255,255,255,160),spacing=10)
    review_line(b,862,545,'1.1k','lunar','Small, warm and smart.')
    d.text((862,600),'Unwatched  ·  IMDb 7+  ·  Sci-Fi',font=font('m',22),fill=(255,255,255,120))
    bx=510
    for i,t in enumerate(['▶  Play','Another one','Trailer']):
        w=d.textlength(t,font=font('s',26))+56
        d.rounded_rectangle([bx,760,bx+w,820],radius=30,fill=(255,255,255,240) if i==0 else (255,255,255,28),outline=None if i==0 else (255,255,255,70),width=2)
        d.text((bx+w/2,790),t,font=font('s',26),fill=(0,0,0,255) if i==0 else (255,255,255,230),anchor='mm'); bx+=w+16
    hints2(b,[('A','Select'),('Y','Another one'),('B','Close')]); return b
def person():
    b=glow_bg((90,60,40),strength=0.4); header(b,active='Movies'); d=BD(b)
    ph=Image.new('RGBA',(220,220)); m=art(220,220,5).resize((220,220)); mk=Image.new('L',(220,220),0); ImageDraw.Draw(mk).ellipse([0,0,219,219],fill=255); ph.paste(m,(0,0),mk); b.alpha_composite(ph,(110,170))
    d.text((370,190),'Elena Varga',font=font('b',64),fill='white')
    d.text((373,280),'Actor  ·  Born 1988  ·  32 films, 4 series',font=font('m',27),fill=(255,255,255,170))
    d.text((373,330),'Known for Glass Coast, Northfall and Low Tide.',font=font('r',26),fill=(255,255,255,150))
    chips(b,450,['Best rated','Newest','Movies','Series','Not watched'],'Best rated')
    rowtitle(b,110,540,'Filmography   ·   sorted by IMDb'); x=110
    sc=['8.4','8.1','7.9','7.8','7.6','7.5','7.3','7.1']
    for k in range(8): card(b,x,592,190,285,k+2,focus=(k==0),r=12); poster_badge(b,x,592,190,285,sc[k]); x+=220
    d.text((110,905),'Glass Coast  ·  2025  ·  as Nora',font=font('m',24),fill=(255,255,255,170))
    hints(b,style='none'); return b
def phone():
    b=glow_bg((70,70,80),strength=0.35); header(b,active=None); d=BD(b)
    d.text((110,150),'Phone remote',font=font('b',54),fill='white')
    d.text((112,222),'Options  ›  Phone remote. Type searches and control playback from your phone.',font=font('r',25),fill=(255,255,255,140))
    panel(b,110,300,1810,880,190); qr(b,190,380,400,seed=9)
    d.text((700,390),'1   Install Kore (free) on your phone',font=font('m',30),fill='white')
    d.text((700,460),'2   Scan this code with it',font=font('m',30),fill='white')
    d.text((700,530),'3   Use its keyboard to type, or the mic',font=font('m',30),fill='white')
    d.text((700,640),'Same Wi-Fi as the Xbox. Pairs once, remembered after that.',font=font('r',25),fill=(255,255,255,140))
    hints2(b,[('B','Back')]); return b
def year():
    b=glow_bg((110,50,120),strength=0.5); header(b,active=None); d=BD(b)
    d.text((110,150),'Your 2026',font=font('b',72),fill='white')
    d.text((113,250),'From your Trakt history',font=font('r',27),fill=(255,255,255,150))
    stats=[('412','hours watched'),('38','movies'),('17','series'),('Sci-Fi','top genre')]; x=110
    for v,l in stats:
        panel(b,x,320,x+400,500,170); d.text((x+36,350),v,font=font('b',70),fill='white'); d.text((x+38,450),l,font=font('m',26),fill=(255,255,255,160)); x+=430
    rowtitle(b,110,560,'Most watched'); x=110
    for k in range(5): card(b,x,610,330,186,k+3,label=TITLES[(k+3)%len(TITLES)],focus=(k==0)); x+=360
    d.text((110,840),'Busiest month: March  ·  Longest binge: Northfall, 7 episodes in one night',font=font('m',25),fill=(255,255,255,160))
    hints2(b,[('A','Open'),('B','Back')]); return b
for n,f in [('q_week',week),('q_toast',toast),('q_surprise',surprise),('q_person',person),('q_phone',phone),('q_year',year)]: f().convert('RGB').save(n+'.jpg',quality=92)
print('ok')
