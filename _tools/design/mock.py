from PIL import Image, ImageDraw, ImageFont, ImageFilter
class BD:
    # draws on a transparent layer and composites onto base after each call
    def __init__(self,base): self.base=base
    def __getattr__(self,name):
        def f(*a,**k):
            layer=Image.new('RGBA',self.base.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
            r=getattr(d,name)(*a,**k); self.base.alpha_composite(layer); return r
        return f
    def textlength(self,*a,**k): return ImageDraw.Draw(self.base).textlength(*a,**k)
import random, math
W,H=1920,1080
F='/usr/share/fonts/opentype/inter/'
def font(w,s): return ImageFont.truetype(F+{'r':'Inter-Regular.otf','m':'Inter-Medium.otf','s':'Inter-SemiBold.otf','b':'Inter-Bold.otf'}[w],s)
BG=Image.open('/home/claude/kodi_personal/src/service.kodipersonal.setup/resources/backgrounds/xbox_night_bg.jpg').convert('RGBA').resize((W,H))
TITLES=['Orbit Line','Quiet Harbor','Red Meridian','Glass Coast','The Long Signal','Northfall','Paper Moons','Hollow Bay','Cinder Road','Low Tide','Static Hearts','Kestrel']
PAL=[((40,70,120),(150,90,160)),((20,90,80),(200,170,90)),((120,40,40),(230,140,60)),((30,40,90),(80,170,200)),((60,60,60),(190,190,170)),((70,30,90),(220,100,120)),((20,60,40),(120,200,140)),((90,70,30),(240,200,120))]
def art(w,h,i,label=None,sub=None):
    a,b=PAL[i%len(PAL)]
    im=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/h; d.line([(0,y),(w,y)],fill=tuple(int(a[k]*(1-t)+b[k]*t) for k in range(3))+(255,))
    r=random.Random(i)
    ov=Image.new('RGBA',(w,h),(0,0,0,0)); od=ImageDraw.Draw(ov)
    for _ in range(3):
        cx,cy,rr=r.randint(0,w),r.randint(0,h),r.randint(h//3,h)
        od.ellipse([cx-rr,cy-rr,cx+rr,cy+rr],fill=(255,255,255,r.randint(18,40)))
    im.alpha_composite(ov.filter(ImageFilter.GaussianBlur(h/6)))
    if label:
        g=Image.new('RGBA',(w,h),(0,0,0,0)); gd=ImageDraw.Draw(g)
        for y in range(h//2,h): gd.line([(0,y),(w,y)],fill=(0,0,0,int(170*(y-h/2)/(h/2))))
        im.alpha_composite(g); d=ImageDraw.Draw(im)
        fs=max(18,int(h*0.11)); d.text((int(w*0.07),h-int(h*0.1)-fs),label,font=font('b',fs),fill='white')
    return im
def rounded(im,r):
    m=Image.new('L',im.size,0); ImageDraw.Draw(m).rounded_rectangle([0,0,im.size[0]-1,im.size[1]-1],radius=r,fill=255)
    out=Image.new('RGBA',im.size,(0,0,0,0)); out.paste(im,(0,0),m); return out
def card(base,x,y,w,h,i,label=None,focus=False,progress=None,r=14):
    c=rounded(art(w,h,i,label),r)
    if focus:
        s=1.06; w2,h2=int(w*s),int(h*s); c=c.resize((w2,h2)); x-= (w2-w)//2; y-=(h2-h)//2; w,h=w2,h2
        sh=Image.new('RGBA',(w+80,h+80),(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle([40,50,w+40,h+50],radius=r,fill=(0,0,0,150))
        base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)),(x-40,y-40))
    base.alpha_composite(c,(x,y))
    d=BD(base)
    if focus: d.rounded_rectangle([x-4,y-4,x+w+3,y+h+3],radius=r+4,outline=(255,255,255,255),width=4)
    if progress is not None:
        d.rounded_rectangle([x+16,y+h-18,x+w-16,y+h-12],radius=3,fill=(255,255,255,70))
        d.rounded_rectangle([x+16,y+h-18,x+16+int((w-32)*progress),y+h-12],radius=3,fill=(255,255,255,235))
    return w,h
TB=dict(TAB=29,Y=72,RIGHT=W-110,ICON=34)
def _scrim(base):
    g=Image.new('RGBA',(W,190),(0,0,0,0)); gd=ImageDraw.Draw(g)
    for y in range(190): gd.line([0,y,W,y],fill=(0,0,0,int(150*(1-y/190)**1.6)))
    base.alpha_composite(g,(0,0))
def _icon_search(d,x,y,c):
    d.ellipse([x+2,y+2,x+24,y+24],outline=c,width=3); d.line([x+21,y+21,x+31,y+31],fill=c,width=3)
def _icon_aerial(d,x,y,c):
    d.rounded_rectangle([x,y+3,x+34,y+31],radius=6,outline=c,width=3)
    d.line([x+4,y+27,x+13,y+16,x+20,y+23,x+25,y+18,x+31,y+27],fill=c,width=3,joint='curve'); d.ellipse([x+22,y+8,x+28,y+14],fill=c)
def _icon_settings(d,x,y,c):
    import math as _m
    cx,cy=x+17,y+17
    for k in range(8):
        a=k*_m.pi/4
        d.line([cx+11*_m.cos(a),cy+11*_m.sin(a),cx+16*_m.cos(a),cy+16*_m.sin(a)],fill=c,width=5)
    d.ellipse([cx-12,cy-12,cx+12,cy+12],outline=c,width=4)
    d.ellipse([cx-4,cy-4,cx+4,cy+4],outline=c,width=3)
def _icon_moon(d,x,y,c,bg=(0,0,0,0)):
    d.ellipse([x,y,x+22,y+22],fill=c)
def header(base,active='For You',tabs=('For You','Discover','Movies','Series','YouTube','Live TV'),x0=110,tab_focus=False,icon_focus=None,now_playing=None):
    icon_focus=icon_focus or ('aerial' if globals().get('AERIAL_FOCUS') else None)
    _scrim(base); d=BD(base); x=x0; cy=TB['Y']
    for t in tabs:
        on=(t==active); f=font('s' if on else 'm',TB['TAB']); tw=d.textlength(t,font=f)
        if on and tab_focus:
            d.rounded_rectangle([x-20,cy-26,x+tw+20,cy+26],radius=26,fill=(255,255,255,235))
            d.text((x,cy),t,font=f,fill=(0,0,0,255),anchor='lm')
        else:
            d.text((x,cy),t,font=f,fill=(255,255,255,255) if on else (255,255,255,125),anchor='lm')
            if on: d.rounded_rectangle([x,cy+24,x+tw,cy+28],radius=2,fill=(255,255,255,235))
        x+=tw+50
    # right cluster: [now playing] [search] [aerial] | time  weather
    R=TB['RIGHT']; f_t=font('s',29); f_w=font('m',26)
    wtxt='18\u00b0'; ww=d.textlength(wtxt,font=f_w)
    d.text((R,cy),wtxt,font=f_w,fill=(255,255,255,170),anchor='rm')
    mx=R-ww-36; mm=Image.new('L',(22,22),0); md=ImageDraw.Draw(mm); md.ellipse([0,0,21,21],fill=255); md.ellipse([7,-4,27,16],fill=0)
    moon=Image.new('RGBA',(22,22),(255,255,255,170)); moon.putalpha(mm); base.alpha_composite(moon,(int(mx),cy-11))
    tx=mx-14; tw=d.textlength('21:40',font=f_t); d.text((tx,cy),'21:40',font=f_t,fill=(255,255,255,235),anchor='rm')
    dx=tx-tw-30; d.line([dx,cy-16,dx,cy+16],fill=(255,255,255,50),width=2)
    ix=dx-30-34
    for name,fn in (('settings',_icon_settings),('aerial',_icon_aerial),('search',_icon_search)):
        foc=(icon_focus==name)
        if foc: d.rounded_rectangle([ix-14,cy-31,ix+48,cy+31],radius=31,fill=(255,255,255,235))
        fn(d,ix,cy-17,(0,0,0,255) if foc else (255,255,255,175)); ix-=34+30
    if now_playing:
        f=font('m',22); w=d.textlength(now_playing,font=f)+70; px=ix+34-w
        d.rounded_rectangle([px,cy-22,px+w,cy+22],radius=22,fill=(255,255,255,26),outline=(255,255,255,50),width=2)
        for k,hh in enumerate((10,18,13)): d.rounded_rectangle([px+18+k*7,cy+9-hh,px+22+k*7,cy+9],radius=2,fill=(120,220,150,255))
        d.text((px+48,cy),now_playing,font=f,fill=(255,255,255,210),anchor='lm')
KEYC={'A':(97,180,66),'B':(222,57,48),'X':(45,126,216),'Y':(232,180,40)}
def hints2(base,items):
    f=font('m',23); d=BD(base)
    widths=[32+10+d.textlength(l,font=f) for _,l in items]; total=sum(widths)+34*(len(items)-1)
    x=(W-total)//2; cy=H-52
    for (k,l),wd in zip(items,widths):
        if k=='V':
            d.ellipse([x,cy-16,x+32,cy+16],fill=(70,70,70,240))
            d.rounded_rectangle([x+8,cy-8,x+19,cy+3],radius=2,outline=(235,235,235,255),width=2); d.rounded_rectangle([x+13,cy-3,x+24,cy+8],radius=2,fill=(70,70,70,255),outline=(235,235,235,255),width=2)
        else:
            d.ellipse([x,cy-16,x+32,cy+16],fill=KEYC[k]+(240,)); d.text((x+16,cy+1),k,font=font('b',18),fill=(16,16,16),anchor='mm')
        d.text((x+42,cy),l,font=f,fill=(255,255,255,195),anchor='lm'); x+=wd+34
def hints(base,alpha=60,style='none'):
    hints2(base,[('A','Select'),('B','Back'),('X','Options')])
def rowtitle(base,x,y,t):
    BD(base).text((x,y),t,font=font('s',30),fill=(255,255,255,235))

# A: Calm hero
def design_a():
    b=BG.copy()
    hero=art(W,700,5).resize((W,700)); fade=Image.new('L',(W,700))
    fd=ImageDraw.Draw(fade)
    for y in range(700): fd.line([(0,y),(W,y)],fill=int(255*(1-y/700)**0.8))
    for x in range(W): pass
    hl=Image.new('RGBA',(W,700),(0,0,0,0)); hl.paste(hero,(0,0),fade)
    lm=Image.new('L',(W,700)); ld=ImageDraw.Draw(lm)
    for x in range(W): ld.line([(x,0),(x,700)],fill=int(255*min(1,max(0,(x-500)/900))))
    hl2=Image.new('RGBA',(W,700),(0,0,0,0)); hl2.paste(hl,(0,0),lm)
    b.alpha_composite(hl2)
    header(b); d=BD(b)
    d.text((110,250),'Quiet Harbor',font=font('b',76),fill='white')
    d.text((112,350),'S2 · E5  "The Lighthouse"   ·   32 min left',font=font('m',30),fill=(255,255,255,190))
    d.text((112,400),'A storm cuts the island off from the mainland, and\nan old signal starts again.',font=font('r',28),fill=(255,255,255,150),spacing=10)
    rowtitle(b,110,560,'Continue Watching')
    x=110
    for i in range(5):
        w,h=card(b,x,615,400,225,i+1,label=TITLES[i+1],focus=(i==0),progress=[0.7,0.3,0.55,0.15,0.8][i]); x+=400+40
    rowtitle(b,110,905,'Up Next')
    x=110
    for i in range(6): card(b,x,955,400,225,i+6); x+=440
    hints(b); return b
# B: Single shelf, full bleed
def design_b():
    b=Image.new('RGBA',(W,H),(0,0,0,255))
    hero=art(W,H,2); b.alpha_composite(hero)
    sh=Image.new('RGBA',(W,H),(0,0,0,0)); sd=ImageDraw.Draw(sh)
    for y in range(H): sd.line([(0,y),(W,y)],fill=(0,0,0,int(235*min(1,max(0,(y-300)/600)))))
    b.alpha_composite(sh)
    sh2=Image.new('RGBA',(W,H),(0,0,0,0)); sd2=ImageDraw.Draw(sh2)
    for x in range(1100): sd2.line([(x,0),(x,H)],fill=(0,0,0,int(140*(1-x/1100))))
    b.alpha_composite(sh2); header(b); d=BD(b)
    d.text((110,420),'Red Meridian',font=font('b',88),fill='white')
    d.text((112,530),'Movie · 2h 08m · Sci-Fi',font=font('m',30),fill=(255,255,255,190))
    d.text((112,590),'Resume  ·  1h 12m left',font=font('s',30),fill=(255,255,255,235))
    rowtitle(b,110,700,'Continue Watching')
    x=110
    for i in range(5):
        card(b,x,755,400,225,i+2,label=TITLES[i+2],focus=(i==0),progress=[0.45,0.3,0.6,0.2,0.8][i]); x+=440
    hints(b,alpha=50); return b
# C: Calm posters
def design_c():
    b=BG.copy(); header(b)
    rowtitle(b,110,170,'Continue Watching')
    x=110
    for i in range(4):
        card(b,x,225,500,281,i+3,label=TITLES[i+3],focus=(i==0),progress=[0.5,0.25,0.65,0.1][i]); x+=540
    rowtitle(b,110,580,'Up Next')
    x=110
    for i in range(8): card(b,x,635,210,315,i+7,r=12); x+=236
    hints(b,alpha=60); return b
for n,f in (('a',design_a),('b',design_b),('c',design_c)):
    f().convert('RGB').save('design_%s.jpg'%n,quality=92)
# hint bar variants
def hb(alpha,style):
    b=BG.copy(); x=110
    for i in range(5): card(b,x,700,400,225,i,label=TITLES[i]); x+=440
    hints(b,alpha=alpha,style=style); return b.crop((0,620,W,H)).convert('RGB')
hb(170,'pill').save('hint_now.jpg',quality=92); hb(60,'pill').save('hint_soft.jpg',quality=92); hb(0,'none').save('hint_none.jpg',quality=92)
print('ok')
