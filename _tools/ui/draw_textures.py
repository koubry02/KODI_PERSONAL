from PIL import Image, ImageDraw  # draws the build's textures (outline, pills, shades)
import os; M=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','')+'src/service.kodipersonal.setup/resources/skins/Default/media/kp/'
S=8
def shape(w,h,box,r,line,fill,name,circle=False):
    a=Image.new('L',(w*S,h*S),0); d=ImageDraw.Draw(a); b=[v*S for v in box]; b=[b[0],b[1],b[2]-1,b[3]-1]
    i=[b[0]+line*S,b[1]+line*S,b[2]-line*S,b[3]-line*S]
    if circle: d.ellipse(b,fill=245); d.ellipse(i,fill=fill)
    else: d.rounded_rectangle(b,r*S,fill=245); d.rounded_rectangle(i,(r-line)*S,fill=fill)
    a=a.resize((w,h),Image.LANCZOS); im=Image.new('RGBA',(w,h),(255,255,255,0)); im.putalpha(a); im.save(M+name)
rl=Image.open(M+'round_line.png').convert('RGBA'); print([rl.getpixel((48,y))[3] for y in range(8)],[rl.getpixel((i,i))[3] for i in range(14)])
shape(96,96,(0,0,96,96),24,4,38,'focus.png')
shape(200,200,(0,0,200,200),0,7,46,'focus_circle.png',True)
shape(160,160,(40,40,120,120),0,3,46,'focus_circlebutton.png',True)
shape(32,8,(0,0,32,8),4,0,255,'bar.png'); 
from PIL import Image
im=Image.new('L',(32*8,64),0); ImageDraw.Draw(im).rounded_rectangle((0,0,255,63),32,fill=255); a=im.resize((32,8),Image.LANCZOS); o=Image.new('RGBA',(32,8),(255,255,255,0)); o.putalpha(a); o.save(M+'bar.png')
import numpy as np
# soft black shades for the film page: left to right, and bottom up
def save(a,n): o=Image.fromarray(a.astype('uint8')).convert('L'); im=Image.new('RGBA',o.size,(0,0,0,0)); im.putalpha(o); im.save(M+n)
x=np.linspace(0,1,960)[None,:].repeat(540,0); rng=np.random.default_rng(1)
s=lambda v:np.clip(v,0,1)**2*(3-2*np.clip(v,0,1))
save(np.clip(255*(1-0.14*s(x/0.10)-0.86*s((x-0.08)/0.66))+rng.uniform(-.7,.7,x.shape),0,255),'shade_left.png')
y=np.linspace(0,1,540)[:,None].repeat(960,1)
save(np.clip(255*s((y-0.42)/0.5)*0.97+rng.uniform(-.7,.7,y.shape),0,255),'shade_bottom.png')
im=Image.new('L',(1600,1600),0); ImageDraw.Draw(im).ellipse((0,0,1599,1599),fill=255); a=im.resize((200,200),Image.LANCZOS); o=Image.new('RGBA',(200,200),(255,255,255,0)); o.putalpha(a); o.save(M+'circle.png')
a=Image.new('L',(1152,1152),0); d=ImageDraw.Draw(a); d.ellipse((0,0,1151,1151),fill=255); d.ellipse((32,32,1119,1119),fill=0); a=a.resize((144,144),Image.LANCZOS); o=Image.new('RGBA',(144,144),(255,255,255,0)); o.putalpha(a); o.save(M+'ring.png')
# the pill behind small messages and Skip intro: dark, a hair of light on the edge, a soft shadow
from PIL import ImageFilter
def pill(name,line,la,fill=(24,24,28,242)):
    W,H,P=128,120,24; s=8
    sh=Image.new('L',(W,H),0); ImageDraw.Draw(sh).rounded_rectangle((P,P+4,W-P-1,H-P+3),36,fill=120); sh=sh.filter(ImageFilter.GaussianBlur(8))
    base=Image.new('RGBA',(W,H),(0,0,0,0)); base.putalpha(sh)
    a=Image.new('L',(W*s,H*s),0); ImageDraw.Draw(a).rounded_rectangle((P*s,P*s,(W-P)*s-1,(H-P)*s-1),36*s,fill=255)
    b=Image.new('L',(W*s,H*s),0); l=line*s; ImageDraw.Draw(b).rounded_rectangle((P*s+l,P*s+l,(W-P)*s-1-l,(H-P)*s-1-l),36*s-l,fill=255)
    a=a.resize((W,H),Image.LANCZOS); b=b.resize((W,H),Image.LANCZOS)
    f=Image.new('RGBA',(W,H),fill[:3]+(0,)); f.putalpha(a.point(lambda v:v*fill[3]//255)); base=Image.alpha_composite(base,f)
    from PIL import ImageChops
    r=Image.new('RGBA',(W,H),(255,255,255,0)); r.putalpha(ImageChops.subtract(a,b).point(lambda v:v*la//255)); Image.alpha_composite(base,r).save(M+name)
pill('pill.png',2,34); pill('pill_focus.png',3,245,(38,38,44,242))
im=Image.new('L',(16*8,32),0); ImageDraw.Draw(im).rounded_rectangle((0,0,127,31),16,fill=255); a=im.resize((16,4),Image.LANCZOS); o=Image.new('RGBA',(16,4),(255,255,255,0)); o.putalpha(a); o.save(M+'tabline.png')
yy=np.linspace(0,1,320)[:,None].repeat(64,1); save(np.clip(248*s(yy/0.55)+rng.uniform(-.6,.6,yy.shape),0,255),'shade_osd.png')
yy=np.linspace(0,1,90)[:,None].repeat(64,1); a=np.clip(255*s(yy/0.8),0,255); o=Image.fromarray(a.astype('uint8')).convert('L'); im=Image.new('RGBA',o.size,(255,255,255,0)); im.putalpha(o); im.save(M+'edge.png')   # a list that goes on
# the card of a message, in two halves: the left one holds the picture, the right one grows with the words
def note():
    W,H,P,R=192,160,28,34; s=8
    sh=Image.new('L',(W,H),0); ImageDraw.Draw(sh).rounded_rectangle((P+2,P+8,W-P-3,H-P+7),R,fill=150); sh=sh.filter(ImageFilter.GaussianBlur(9))
    base=Image.new('RGBA',(W,H),(0,0,0,0)); base.putalpha(sh)
    a=Image.new('L',(W*s,H*s),0); ImageDraw.Draw(a).rounded_rectangle((P*s,P*s,(W-P)*s-1,(H-P)*s-1),R*s,fill=255)
    l=int(1.5*s); b=Image.new('L',(W*s,H*s),0); ImageDraw.Draw(b).rounded_rectangle((P*s+l,P*s+l,(W-P)*s-1-l,(H-P)*s-1-l),R*s-l,fill=255)
    a=a.resize((W,H),Image.LANCZOS); b=b.resize((W,H),Image.LANCZOS)
    f=Image.new('RGBA',(W,H),(30,30,35,0)); f.putalpha(a.point(lambda v:v*250//255)); base=Image.alpha_composite(base,f)
    lit=np.linspace(46,14,H)[:,None].repeat(W,1)/255      # the edge is lighter at the top, as if lit from above
    e=np.asarray(ImageChops.subtract(a,b)).astype(float)*lit
    r=Image.new('RGBA',(W,H),(255,255,255,0)); r.putalpha(Image.fromarray(e.astype('uint8'))); im=Image.alpha_composite(base,r)
    im.crop((0,0,W//2,H)).save(M+'note_l.png'); im.crop((W//2-16,0,W//2+16,H)).save(M+'note_m.png'); im.crop((W-62,0,W,H)).save(M+'note_r.png')
from PIL import ImageChops
note()
