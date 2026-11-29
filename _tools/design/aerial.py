exec(open('cinema.py').read().split("S=[]")[0])
AERIAL_FOCUS=True
b=screen('For You',1,'Continue Watching','land','Quiet Harbor','Series · S2 E5 "The Lighthouse"','Resume · 32 min left',None,'',progress=[0.7,0.3,0.55,0.15,0.8],focus_card=False)
d=BD(b); ww=d.textlength('18\u00b0',font=font('m',26)); tw=d.textlength('21:40',font=font('s',29)); acx=W-110-ww-36-14-tw-30-64-64+17
d.rounded_rectangle([acx-130,124,acx+130,170],radius=12,fill=(20,20,20,235)); d.text((acx,147),'Start Aerial now',font=font('m',22),fill='white',anchor='mm')
b.convert('RGB').save('aerial_button.jpg',quality=92)
AERIAL_FOCUS=False
a=Image.new('RGBA',(W,H)); ad=ImageDraw.Draw(a)
for y in range(H):
    t=y/H; ad.line([0,y,W,y],fill=(int(30+150*t),int(60+90*t),int(110+40*t),255))
import random as _r; rr=_r.Random(4)
for layer,(col,base_y,amp) in enumerate([((70,90,120),620,140),((40,55,80),720,110),((18,24,36),830,80)]):
    pts=[(0,H)]; x=0
    while x<=W:
        pts.append((x,base_y-amp*abs(math.sin(x/260+layer))*rr.uniform(0.6,1.0))); x+=60
    pts+= [(W,H)]; ad.polygon(pts,fill=col+(255,))
a=a.filter(ImageFilter.GaussianBlur(2)); d=BD(a)
v=Image.new('RGBA',(W,H),(0,0,0,0)); vd=ImageDraw.Draw(v)
for y in range(700,H): vd.line([0,y,W,y],fill=(0,0,0,int(160*(y-700)/380)))
a.alpha_composite(v)
d.text((110,900),'Greenland, Disko Bay',font=font('s',34),fill=(255,255,255,230))
d.text((W-110,880),'21:40',font=font('m',72),fill=(255,255,255,235),anchor='ra'); d.text((W-110,972),'18°C  ·  Clear',font=font('m',28),fill=(255,255,255,190),anchor='ra')
a.convert('RGB').save('aerial_running.jpg',quality=92); print('ok')
