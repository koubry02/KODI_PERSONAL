exec(open('common2.py').read())
CH=[('2M Monde','Evening News',(20,30),(21,30),0.6),('Al Aoula','Grand Format',(20,0),(22,0),0.82),('Medi 1 TV','Debate Night',(21,0),(22,0),0.65),('Arryadia','Botola Pro: Live',(20,45),(22,45),0.45),('Chada TV','Music Hits',(21,0),(21,30),0.66),('Aflam TV','Classic Cinema',(19,30),(22,0),0.92),('Assadissa','Documentary',(21,0),(22,0),0.66),('Tamazight','Culture Today',(21,15),(22,15),0.42)]
GROUPS=['Favourites','All channels','Morocco','News','Sports','Movies','Kids','Music']
def logo(b,x,y,s,i,name):
    c=hue(i+2); d=BD(b); d.rounded_rectangle([x,y,x+s,y+s],radius=10,fill=(255,255,255,22))
    d.text((x+s/2,y+s/2),''.join(w[0] for w in name.split()[:2]).upper(),font=font('b',int(s*0.36)),fill=c+(255,),anchor='mm')
def channels():
    b=Image.new('RGBA',(W,H),(0,0,0,255)); b.alpha_composite(glow_bg((40,120,70),cx=1500,cy=200,strength=0.45)); header(b,active='Live TV')
    d=BD(b)
    # groups
    y=180
    for i,g in enumerate(GROUPS):
        sel=(g=='Morocco')
        if sel: d.rounded_rectangle([90,y-8,330,y+44],radius=10,fill=(255,255,255,30))
        d.text((110,y),g,font=font('s' if sel else 'm',27),fill=(255,255,255,235 if sel else 130)); y+=64
    # channel list
    y=170
    for i,(n,p,s,e,pr) in enumerate(CH[:7]):
        foc=(i==0)
        if foc: d.rounded_rectangle([370,y-10,1060,y+100],radius=14,fill=(255,255,255,34),outline=(255,255,255,235),width=3)
        d.text((392,y+28),str(i+1),font=font('m',24),fill=(255,255,255,120))
        logo(b,440,y+4,82,i,n)
        d.text((545,y+8),n,font=font('s',28),fill=(255,255,255,240))
        d.text((545,y+46),p,font=font('r',24),fill=(255,255,255,150))
        d.rounded_rectangle([545,y+82,1030,y+87],radius=2,fill=(255,255,255,40)); d.rounded_rectangle([545,y+82,545+int(485*pr),y+87],radius=2,fill=(255,255,255,200))
        y+=122
    # preview
    pv=rounded(art(720,405,9).resize((720,405)),16); b.alpha_composite(pv,(1100,170))
    d.rounded_rectangle([1116,186,1210,220],radius=8,fill=(220,40,40,230)); d.text((1163,203),'LIVE',font=font('b',20),fill='white',anchor='mm')
    d.text((1100,600),'Evening News',font=font('b',44),fill='white')
    d.text((1102,660),'2M Monde  ·  20:30 – 21:30  ·  32 min left',font=font('m',25),fill=(255,255,255,170))
    d.text((1102,708),'The day\'s main stories from Morocco and around the\nworld, with weather and sport.',font=font('r',24),fill=(255,255,255,140),spacing=10)
    d.text((1102,800),'Next   21:30   Documentary: The Atlas Range',font=font('m',24),fill=(255,255,255,170))
    d.text((1102,846),'◀◀  Catch-up available',font=font('m',22),fill=(255,255,255,120))
    hints2(b,[('A','Watch'),('B','Back'),('X','Options'),('Y','Last channel')]); return b
def guide():
    b=Image.new('RGBA',(W,H),(0,0,0,255)); b.alpha_composite(glow_bg((30,90,140),cx=1500,cy=150,strength=0.35)); header(b,active='Live TV')
    d=BD(b)
    d.text((110,160),'Grand Format',font=font('b',46),fill='white')
    d.text((112,222),'Al Aoula  ·  20:00 – 22:00  ·  Magazine',font=font('m',25),fill=(255,255,255,170))
    d.text((112,262),'Long-form reports from across the country.',font=font('r',24),fill=(255,255,255,140))
    x0,x1=430,1820; t0=20*60; span=180
    def X(h,m): return x0+(h*60+m-t0)/span*(x1-x0)
    for k,t in enumerate(['20:00','20:30','21:00','21:30','22:00','22:30']):
        xx=X(20,30*k); d.text((xx+8,330),t,font=font('m',22),fill=(255,255,255,130)); d.line([xx,365,xx,1000],fill=(255,255,255,18),width=1)
    progs=[[('Evening News',(20,30),(21,30)),('The Atlas Range',(21,30),(22,30))],[('Grand Format',(20,0),(22,0)),('Late Show',(22,0),(23,0))],[('Headlines',(20,0),(21,0)),('Debate Night',(21,0),(22,0)),('Night News',(22,0),(23,0))],[('Pre-match',(20,0),(20,45)),('Botola Pro: Live',(20,45),(22,45))],[('Top 20',(20,0),(21,0)),('Music Hits',(21,0),(21,30)),('Studio Live',(21,30),(23,0))],[('Classic Cinema',(19,30),(22,0)),('Night Film',(22,0),(23,0))],[('Wildlife',(20,0),(21,0)),('Documentary',(21,0),(22,0)),('Science Hour',(22,0),(23,0))]]
    y=380
    for i,(row,(n,*_)) in enumerate(zip(progs,CH)):
        logo(b,110,y,64,i,n); d.text((190,y+18),n,font=font('s',24),fill=(255,255,255,220))
        for j,(pn,s,e) in enumerate(row):
            xa=max(x0,X(*s)); xb=min(x1,X(*e))-6
            if xb<=xa: continue
            sel=(i==1 and j==0)
            d.rounded_rectangle([xa,y,xb,y+64],radius=10,fill=(255,255,255,60 if sel else 22),outline=(255,255,255,235) if sel else None,width=3 if sel else 0)
            d.text((xa+16,y+18),pn,font=font('s' if sel else 'm',23),fill=(255,255,255,240 if sel else 170))
        y+=86
    nx=X(21,3); d.line([nx,365,nx,1000],fill=(255,80,80,230),width=3); d.ellipse([nx-7,358,nx+7,372],fill=(255,80,80,255))
    bx=X(21,30)
    for yy in [380+86*2]:
        pass
    # bell on a programme
    xb=X(22,0); yb=380+86*3
    bd=BD(b); bd.text((X(20,45)+16+bd.textlength('Botola Pro: Live',font=font('m',23))+14,yb+20),'🔔',font=font('m',20),fill=(0,0,0,0))
    bx0=X(20,45)+16+bd.textlength('Botola Pro: Live',font=font('m',23))+16
    bd.ellipse([bx0,yb+22,bx0+20,yb+42],outline=(255,210,90,255),width=3); bd.line([bx0+10,yb+42,bx0+10,yb+46],fill=(255,210,90,255),width=3)
    panel(b,1330,150,1810,290,235)
    bd.text((1360,175),'Reminder set',font=font('m',22),fill=(255,210,90,255))
    bd.text((1360,208),'Botola Pro: Live',font=font('s',28),fill='white')
    bd.text((1360,248),'You\'ll get a message at 20:40',font=font('r',22),fill=(255,255,255,160))
    hints2(b,[('A','Watch'),('B','Back'),('X','Remind me'),('Y','Now')]); return b
channels().convert('RGB').save('tv_channels.jpg',quality=92); guide().convert('RGB').save('tv_guide.jpg',quality=92); print('ok')
