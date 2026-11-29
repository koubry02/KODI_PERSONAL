exec(open('nextup.py').read().split("def ep():")[0])
def panel(b,x0,y0,x1,y1,a=225):
    BD(b).rounded_rectangle([x0,y0,x1,y1],radius=22,fill=(14,14,14,a),outline=(255,255,255,40),width=2)
def toggle(b,x,y,on):
    d=BD(b); d.rounded_rectangle([x,y,x+90,y+40],radius=20,fill=(70,190,110,255) if on else (255,255,255,50))
    cx=x+70 if on else x+20; d.ellipse([cx-16,y+4,cx+16,y+36],fill='white')
def setting_rows(b,rows,y=300,focus=0,x0=110,x1=1810,h=96,gap=110):
    d=BD(b)
    for i,(t,s,v) in enumerate(rows):
        foc=(i==focus)
        d.rounded_rectangle([x0,y,x1,y+h],radius=16,fill=(255,255,255,34 if foc else 16),outline=(255,255,255,235) if foc else None,width=3 if foc else 0)
        d.text((x0+35,y+(h/2-31 if s else h/2-16)),t,font=font('s',27),fill='white')
        if s: d.text((x0+35,y+h/2+7),s,font=font('r',22),fill=(255,255,255,140))
        if isinstance(v,bool): toggle(b,x1-130,y+h/2-20,v)
        elif v: d.text((x1-40,y+h/2),v+'   ›',font=font('m',25),fill=(255,255,255,200),anchor='rm')
        y+=gap
def qr(b,x,y,s,seed=3):
    d=BD(b); d.rounded_rectangle([x-18,y-18,x+s+18,y+s+18],radius=16,fill=(255,255,255,255))
    n=25; c=s/n; r=random.Random(seed)
    for i in range(n):
        for j in range(n):
            fin=lambda a,b2: (a<7 and b2<7) or (a<7 and b2>=n-7) or (a>=n-7 and b2<7)
            if fin(i,j):
                ii,jj=i%(n-7) if i>=n-7 else i, j%(n-7) if j>=n-7 else j
                on=(ii in (0,6) or jj in (0,6) or (2<=ii<=4 and 2<=jj<=4))
            else: on=r.random()<0.48
            if on: d.rectangle([x+j*c,y+i*c,x+(j+1)*c-0.5,y+(i+1)*c-0.5],fill=(0,0,0,255))
def qbadges(b,x,y,items,size=22):
    d=BD(b); f=font('s',size)
    for t in items:
        w=d.textlength(t,font=f)+24; d.rounded_rectangle([x,y,x+w,y+size+16],radius=7,outline=(255,255,255,170),width=2)
        d.text((x+w/2,y+(size+16)/2),t,font=f,fill=(255,255,255,230),anchor='mm'); x+=w+10
    return x
