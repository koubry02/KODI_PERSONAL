# Makes the sounds of the menus. Run: python3 _tools/draw_sounds.py [tv|tvdeep|precision|cinema|liquid|halo|glass|pulse|aura]
#
# Nine styles were made (owner, 2026-12-29: "high end, bleeding edge"); STYLE is
# the one he chose, the first Glass. Every sound is written twice: for two
# speakers, and in 7.1 where it moves around the room (resources/lib/sounds.py
# says how Kodi gets to play that). Moving is heard hundreds of times an evening,
# so it is the shortest and the quietest.
import os
import struct
import sys

import numpy as np

STYLE = 'glass'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'service.kodipersonal.setup', 'resources', 'sounds')
R=48000; rng=np.random.default_rng(11)
T=lambda s: np.arange(int(R*s))/R
def env(t,a,d,p=1.0): return (1-np.exp(-t/a))*np.exp(-(t/d)**p)
def glide(f0,f1,t,tau): return 2*np.pi*np.cumsum(f1+(f0-f1)*np.exp(-t/tau))/R
def band(x,f,q=1.0,kind='bp'):
    """state variable filter, f may move"""
    f=np.broadcast_to(f,x.shape); lo=bp=0.0; out=np.empty_like(x); g=np.tan(np.pi*np.minimum(f,20000)/R); k=1/q
    ic1=ic2=0.0
    for i in range(len(x)):
        a1=1/(1+g[i]*(g[i]+k)); a2=g[i]*a1; a3=g[i]*a2
        v3=x[i]-ic2; v1=a1*ic1+a2*v3; v2=ic2+a2*ic1+a3*v3
        ic1=2*v1-ic1; ic2=2*v2-ic2
        out[i]=v1*k if kind=='bp' else v2 if kind=='lp' else x[i]-k*v1-v2
    return out
def spark(f=6500,ms=1.4,q=1.2):
    t=T(.02); return band(rng.standard_normal(len(t)),f,q)*np.exp(-t/(ms/1000))
def haptic(f=230,ms=9):
    t=T(.06); return np.sin(glide(f*1.9,f,t,.0025))*env(t,.0006,ms/1000)
def sub(f0,f1,tau,dur,drive=2.2):
    t=T(dur); x=np.sin(glide(f0,f1,t,tau))*env(t,.0025,dur/4.5,1.15); return np.tanh(x*drive)/np.tanh(drive)
def glass(f,dur,bright=1.0,det=0.0):
    t=T(dur); x=np.zeros_like(t)
    for r,a,d in ((1,1,1),(2.003,.28,.7),(2.76,.34*bright,.42),(5.40,.20*bright,.2),(8.93,.08*bright,.1)):
        if f*r<17000: x+=a*np.sin(2*np.pi*f*r*(1+det*rng.uniform(-1,1))*t+rng.uniform(0,.3))*env(t,.0022,dur/5*d)
    return x
def silk(f,dur,open_=(500,4200),attack=.02,tau=.06,voices=5,spread=.006,decay=4.2):
    """a soft synth note whose filter opens"""
    t=T(dur); x=np.zeros_like(t)
    for v in np.linspace(-1,1,voices):
        ph=(f*(1+spread*v)*t+rng.uniform())%1; s=2*ph-1
        x+=s
    cut=open_[0]+(open_[1]-open_[0])*(1-np.exp(-t/tau))*np.exp(-t/(dur*.35))+120
    return band(x/voices,cut,.8,'lp')*env(t,attack,dur/decay)
def air(f0,f1,dur,q=1.4,peak=.6):
    t=T(dur); u=t/dur; e=np.where(u<peak,(u/peak)**2.2,((1-u)/(1-peak))**2); return band(rng.standard_normal(len(t)),f0*(f1/f0)**u,q)*e
def dust(n,lo,hi,dur):
    """glitter: [(start, sound, angle)]"""
    out=[]
    for i in range(n):
        s=dur*rng.uniform()**1.6; f=rng.uniform(lo,hi); d=rng.uniform(.03,.09); t=T(d*4)
        out.append((s,np.sin(2*np.pi*f*t)*env(t,.0015,d)*rng.uniform(.3,1),rng.uniform(-170,170)))
    return out
AROUND=[-30,30,0,None,-150,150,-90,90]
def place(a,wide):
    if not wide:
        p=np.sin(np.radians(a))*.85; return np.array([np.cos((p+1)*np.pi/4),np.sin((p+1)*np.pi/4)])
    ring=sorted((v,i) for i,v in enumerate(AROUND) if v is not None); ring.append((ring[0][0]+360,ring[0][1])); a=(a+180)%360-180
    if a<ring[0][0]: a+=360
    out=np.zeros(8)
    for (p,i),(q,j) in zip(ring,ring[1:]):
        if p<=a<=q: f=(a-p)/(q-p); out[i],out[j]=np.cos(f*np.pi/2),np.sin(f*np.pi/2); break
    return out
def mix(wide,parts,verb=.6,wet=.2,pre=.012,bright=6500,lowcut=350):
    n=max(int(p[0]*R)+len(p[1]) for p in parts)+int(verb*R)+2000; C=8 if wide else 2; dry=np.zeros((n,C)); send=np.zeros(n)
    for p in parts:
        s,x,ang=p[0],p[1],p[2]; lev=p[3] if len(p)>3 else 1; snd=p[4] if len(p)>4 else 1; lfe=p[5] if len(p)>5 else 0
        angs=ang if isinstance(ang,list) else [ang]; g=sum(place(a,wide) for a in angs); g=g/np.sqrt((g**2).sum())*lev; a=int(s*R)
        dry[a:a+len(x)]+=x[:,None]*g; send[a:a+len(x)]+=x*lev*snd
        if wide and lfe: dry[a:a+len(x),3]+=x*lev*lfe
    out=dry.copy()
    if wet:
        t=T(verb)
        for c in range(C):
            if wide and AROUND[c] is None: continue
            tail=rng.standard_normal(len(t)); tail=band(band(tail,bright,.6,'lp'),lowcut,.6,'hp')*np.exp(-t/(verb/6.2))*(1-np.exp(-t/.004))
            d=int((pre+(.013 if wide and c>3 else 0)+rng.uniform(0,.004))*R); tail=np.concatenate([np.zeros(d),tail])[:len(t)]; tail/=np.sqrt((tail**2).sum())
            m=2*n; out[:,c]+=np.fft.irfft(np.fft.rfft(send,m)*np.fft.rfft(tail,m),m)[:n]*wet*(.55 if wide else .75)
    return out
def norm(x,db):
    x=x/np.max(np.sqrt((x**2).sum(1)))*10**(db/20)*1.3; k=np.nonzero(np.abs(x).max(1)>10**(-74/20))[0][-1]+1; x=x[:k]; e=min(k,960); x[-e:]*=np.linspace(1,0,e)[:,None]; return x
F=2**(1/12)
def GLASS(w):
    mv=lambda f,a:norm(mix(w,[(0,spark(7500,.9),a,.5,.3),(0,glass(f,.11,.7),a,.8,.6),(0,haptic(300,5),a,.35,0)],.25,.10),-27)
    o={'left':mv(1975,-55),'right':mv(2217,55),'up':mv(2349,[-30,30]),'down':mv(1865,[-30,30])}
    o['select']=norm(mix(w,[(0,spark(8000,1.2),0,.6,.2),(0,sub(170,58,.018,.20),0,.9,0,.6),(.004,glass(1318.5,.5,1),-35,.42),(.030,glass(1975.5,.6,.9),40,.46)]+[(.03+s,x,a,.10) for s,x,a in dust(14,5200,11000,.22)],.75,.26),-17)
    o['back']=norm(mix(w,[(0,glass(1318.5,.16,.6)[::-1],[-120,120],.34),(.135,spark(6000,1.0),0,.4,.2),(.135,sub(120,52,.02,.17),0,.8,0,.5),(.137,glass(987.8,.40,.6),0,.42)],.6,.22),-18)
    o['menu']=norm(mix(w,[(0,air(900,7800,.20,1.6,.8),100,.55,.5),(.13,sub(130,60,.02,.18),0,.55,0,.4),(.14,glass(1760,.45,.8),50,.36)]+[(.14+s,x,a,.08) for s,x,a in dust(10,5000,10000,.18)],.65,.24),-19)
    o['message']=norm(mix(w,[(0,sub(110,55,.03,.35),0,.6,0,.5),(0,glass(1174.7,1.3,.8),-60,.5),(.075,glass(1760,1.4,.8),90,.5),(.15,glass(2637,1.5,.7),-140,.42),(0,silk(293.7,1.2,(300,2600),.05),[-30,30],.35)]+[(.12+s,x,a,.09) for s,x,a in dust(34,5000,12000,.8)],1.7,.42,.02),-18)
    return o
def PULSE(w):
    mv=lambda f,a:norm(mix(w,[(0,spark(5200,.7,1.6),a,.55,0),(0,haptic(f,8),a,1,0)],.05,0),-25)
    o={'left':mv(205,-40),'right':mv(232,40),'up':mv(245,[-30,30]),'down':mv(190,[-30,30])}
    o['select']=norm(mix(w,[(0,spark(6200,1.1),0,.7,.6),(0,sub(260,46,.022,.30,3),0,1,.05,.8),(.012,silk(146.8,.28,(300,3400),.006,.02),[-35,35],.35,.8)],.45,.14),-15)
    o['back']=norm(mix(w,[(0,spark(3600,1.0),0,.5,.5),(0,sub(120,44,.03,.24,2.6),0,1,.05,.7),(.0,silk(110,.22,(1900,260),.004,.05),[-35,35],.30,.8)],.35,.12),-16)
    o['menu']=norm(mix(w,[(0,air(300,5200,.17,1.1,.86),90,.55,.5),(.145,spark(6000,1),30,.5,.5),(.145,sub(200,50,.02,.24,2.8),0,.9,.05,.7)],.4,.14),-17)
    o['message']=norm(mix(w,[(0,sub(210,55,.02,.22,2.6),0,.8,.05,.6),(.17,sub(210,55,.02,.30,2.6),0,1,.05,.7),(0,silk(293.7,.35,(400,5200),.004,.02),-50,.4),(.17,silk(440,1.1,(400,6000),.006,.03),70,.42),(.17,silk(587.3,1.1,(400,5200),.008,.05),-120,.28)],1.1,.28),-17)
    return o
def AURA(w):
    mv=lambda f,a:norm(mix(w,[(0,air(f*2.2,f*3.4,.05,1.1,.25),a,.8,.5),(0,silk(f/4,.09,(500,2600),.003,.01),a,.35,.5),(0,haptic(200,6),a,.45,0)],.25,.14),-26)
    o={'left':mv(1500,-60),'right':mv(1780,60),'up':mv(1900,[-30,30]),'down':mv(1400,[-30,30])}
    ch=lambda fs,s,d,l,op,att,angs:[(s,silk(f,d,op,att,.05),a,l) for f,a in zip(fs,angs)]
    o['select']=norm(mix(w,[(0,sub(150,62,.02,.22,1.8),0,.8,0,.6),(0,air(2500,9000,.12,1,.2),[-60,60],.22)]+ch((293.7,440,659.3,880),0,.42,.26,(500,6200),.006,(-30,30,-110,110)),.8,.28),-17)
    o['back']=norm(mix(w,[(0,sub(110,55,.03,.2,1.8),0,.7,0,.5),(0,air(7000,1500,.13,1,.2),[-110,110],.24)]+ch((220,329.6,440),0,.32,.28,(3800,500),.006,(-110,110,0)),.6,.22),-18)
    o['menu']=norm(mix(w,[(0,air(600,6500,.24,1.2,.75),90,.42)]+ch((293.7,440,659.3),.06,.45,.26,(350,5200),.05,(90,40,-30)),.7,.25),-19)
    o['message']=norm(mix(w,[(0,sub(98,49,.05,.5,1.6),0,.5,0,.5),(0,air(1500,9000,.6,1,.5),[-90,90],.12)]+ch((293.7,440,587.3),0,1.7,.24,(300,4200),.09,(-30,30,0))+ch((880,1318.5),.22,1.7,.22,(500,7000),.05,(-120,120)),1.8,.40,.02),-18)
    return o


def fm(f0,f1,tau,dur,ratio=3.5,index=2.2,idecay=.012,attack=.002,decay=5.0):
    """clean digital glass: a pure tone that starts with a flash of overtones"""
    t=T(dur); ph=glide(f0,f1,t,tau); return np.sin(ph+index*np.exp(-t/idecay)*np.sin(ph*ratio))*env(t,attack,dur/decay)
def grains(n,f,span,wide=170,lo=.004,hi=.014,close=False):
    """a light digital texture: tiny pieces of the same note, octaves up, flying off"""
    out=[]
    for i in range(n):
        u=(i+rng.uniform(0,.7))/n; d=rng.uniform(lo,hi); t=T(d*5); m=rng.choice([2,3,4,6]); v=1-u if close else u
        x=np.sin(2*np.pi*f*m*t+1.2*np.exp(-t/.002)*np.sin(2*np.pi*f*m*2.01*t))*np.sin(np.pi*np.minimum(t/(d*1.2),1))**2*np.exp(-t/d)
        out.append((span*u**1.3,x,(1 if i%2 else -1)*wide*v**.7,(1-u)**1.4*rng.uniform(.5,1)*(4/(m+2)),.9))
    return out
def shift(parts,s,g): return [(p[0]+s,p[1],p[2],p[3]*g)+tuple(p[4:]) for p in parts]
def HALO(w):
    def mv(f,a): return norm(mix(w,[(0,fm(f*1.28,f,.004,.055,2.0,.9,.004,.0016,5.5),a,1,.8),(0,spark(6800,1.3,.9),a,.20,.5),(0,haptic(210,5),a,.22,0)],.16,.10,.004,7000,700),-28)
    o={'left':mv(1108,-50),'right':mv(1244,50),'up':mv(1318,[-28,28]),'down':mv(1046,[-28,28])}
    o['select']=norm(mix(w,[(0,spark(7200,1.6,.8),0,.34,.6),(0,fm(740,880,.012,.26,3.5,1.6,.010,.0018,5),0,.75),(.022,fm(1244,1318.5,.010,.34,2.0,1.1,.014,.003,5),[-45,45],.50),(0,sub(110,64,.02,.13,1.2),0,.30,0,.7)]+shift(grains(16,1318.5,.17),.02,.17),.42,.20,.008,7500,500),-19)
    o['back']=norm(mix(w,[(0,spark(4600,1.8,.8),0,.26,.6),(0,fm(1046,880,.016,.22,2.0,1.1,.010,.0025,5),[-80,80],.42),(.020,fm(784,659.3,.016,.28,3.5,1.0,.012,.003,5),0,.70),(0,sub(92,58,.02,.12,1.2),0,.26,0,.7)]+shift(grains(11,880,.12,close=True),.0,.13),.36,.18,.008,5200,450),-20.5)
    sweep=silk(293.7,.40,(260,5600),.05,.09,5,.008,3.6)
    o['menu']=norm(mix(w,[(0,air(1400,7600,.26,1.0,.7),80,.30,.6),(0,sweep,[20,95],.42),(.07,fm(1318.5,1480,.03,.32,2.0,1.0,.016,.012,5),45,.40)]+shift(grains(14,1480,.18),.07,.13),.45,.20,.008,7500,450),-21)
    o['message']=norm(mix(w,[(0,spark(7000,1.4),0,.18,.5),(0,fm(1174.7,1174.7,1,.62,3.5,1.5,.020,.003,4.6),-40,.62),(.115,fm(1760,1760,1,.80,2.0,1.2,.026,.004,4.6),70,.55),(.115,silk(587.3,.75,(500,4800),.03,.07),[-130,130],.22)]+shift(grains(26,1760,.42),.12,.16),.85,.30,.014,8000,450),-20)
    o['no']=norm(mix(w,[(0,fm(466,440,.01,.10,1.41,.9,.02,.003,4.5),0,1),(0,fm(494,466,.01,.10,1.41,.9,.02,.003,4.5),0,.6),(.095,fm(415,392,.01,.13,1.41,.9,.02,.003,4.5),0,.9)],.18,.10,.006,3000,300),-22)
    return o


# ---- things, not tones: a struck body is a cloud of modes that ring for a moment ----
def body(base,n,spread,ring,hard,dur,seed,damp=.85,tilt=.55):
    """base: lowest mode, spread: how far apart, ring: seconds the lowest rings, hard: Hz the contact reaches"""
    g=np.random.default_rng(seed); t=T(dur); x=np.zeros_like(t); f=base
    for i in range(n):
        if f>19000: break
        d=ring*(base/f)**damp; a=(base/f)**tilt/np.sqrt(1+(f/hard)**4)
        x+=a*g.uniform(.45,1)*np.sin(2*np.pi*f*t+g.uniform(0,.5))*np.exp(-t/d)
        f+=base*spread*g.uniform(.45,1.55)
    c=T(.0035); k=np.sin(np.pi*np.minimum(c/(1.1/hard*2),1))**2; k/=k.sum()
    touch=band(g.standard_normal(len(t)),min(hard,9000),.7)*np.exp(-t/.0011)*.8
    return np.convolve(x+touch,k)[:len(t)]*(1-np.exp(-t/.00025))
def drop(f,rise,dur,decay):
    """a drop of water: a bubble whose note climbs as it dies"""
    t=T(dur); ph=2*np.pi*np.cumsum(f*(1+rise*t/decay*.25))/R; return np.sin(ph)*(1-np.exp(-t/.0012))*np.exp(-t/decay)
def velvet(f0,f1,dur,tau=.05):
    """pressure, not a note: a very soft deep push with warm overtones"""
    t=T(dur); ph=glide(f0,f1,t,tau); x=np.sin(ph)+.33*np.sin(2*ph+.4)+.14*np.sin(3*ph); e=np.sin(np.pi/2*np.minimum(t/.010,1))**2*np.exp(-(t/(dur*.30))**1.3); return x*e
def PRECISION(w):
    def click(seed,base,a,db,two=.011,lvl=.42):
        return norm(mix(w,[(0,body(base,26,.23,.0065,8500,.05,seed),a,1,1),(two,body(base*1.31,22,.27,.0045,11000,.04,seed+50),a,lvl,1)],.10,.055,.002,9000,900),db)
    o={'left':click(3,1750,-50,-28),'right':click(4,1950,50,-28),'up':click(5,2080,[-28,28],-28),'down':click(6,1620,[-28,28],-28)}
    o['select']=norm(mix(w,[(0,body(1180,34,.21,.013,9000,.09,11),0,1,1),(.016,body(2350,26,.25,.007,12500,.06,12),[-35,35],.55,1),(0,velvet(150,82,.11,.02),0,.42,.1,.8),(.018,air(5200,9500,.13,.8,.12),[-70,70],.10,1)],.22,.10,.003,9000,600),-18)
    o['back']=norm(mix(w,[(0,body(2050,24,.25,.006,9500,.05,21),[-90,90],.5,1),(.022,body(980,30,.22,.012,6500,.09,22),0,1,1),(.022,velvet(128,72,.11,.02),0,.45,.1,.8)],.20,.09,.003,7000,500),-19)
    o['menu']=norm(mix(w,[(0,air(1500,8800,.15,.9,.88),95,.34,.8)]+[(.022*i,body(1700*1.12**i,18,.27,.0042,10500,.03,40+i),95-13*i,.16+.05*i,1) for i in range(6)]+[(.150,body(1250,30,.22,.012,9500,.08,33),35,.85,1),(.150,velvet(140,80,.10,.02),20,.32,.1,.8)],.24,.11,.003,9000,600),-19.5)
    o['message']=norm(mix(w,[(0,body(1480,30,.2,.02,9000,.14,51),-45,.6,1),(.09,body(1480,34,.2,.055,11000,.40,51),60,.85,1),(.09,glass(2217,.75,.4,.001),[-110,110],.15,1),(.09,velvet(120,74,.2,.03),0,.32,.2,.8)],.7,.24,.010,9000,450),-19)
    o['no']=norm(mix(w,[(0,body(420,20,.31,.010,2600,.07,61),0,1,1),(.075,body(390,20,.31,.012,2400,.08,61),0,1,1)],.14,.07,.003,4000,250),-20)
    return o
def CINEMA(w):
    def puff(f,a,db): return norm(mix(w,[(0,velvet(f*1.35,f,.085,.012),a,1,.5),(0,air(3600,2400,.045,.7,.12),a,.42,1),(0,spark(9000,.8,.7),a,.10,1)],.22,.12,.004,6500,500),db)
    o={'left':puff(262,-55,-27),'right':puff(294,55,-27),'up':puff(311,[-28,28],-27),'down':puff(247,[-28,28],-27)}
    pad=lambda fs,d,att,op: [(0,silk(f,d,op,att,.09,7,.010,3.4),a,.17) for f,a in zip(fs,(-40,40,-125,125))]
    o['select']=norm(mix(w,[(0,velvet(190,70,.30,.028),0,1,.25,.9),(0,spark(8200,1.2,.7),0,.16,1),(.004,air(7600,1800,.30,.7,.05),[-75,75],.26,1)]+shift(pad((146.8,220,293.7,440),.50,.012,(300,3600)),.01,1),.75,.26,.012,6500,300),-17)
    o['back']=norm(mix(w,[(0,air(1500,5200,.10,.7,.93),[-120,120],.30,1),(.092,velvet(130,58,.26,.03),0,1,.25,.9)]+shift(pad((110,164.8,220,329.6),.40,.010,(2600,300)),.09,.9),.60,.22,.012,4800,260),-18)
    o['menu']=norm(mix(w,[(0,air(420,7200,.30,.8,.82),100,.42,1),(.20,velvet(150,74,.26,.03),25,.75,.25,.8)]+shift(pad((146.8,220,329.6,440),.60,.09,(250,5200)),.06,1.1),.80,.28,.012,7500,300),-19)
    o['message']=norm(mix(w,[(0,velvet(110,73,.55,.06),0,.75,.3,.8)]+pad((146.8,293.7,440,587.3),1.3,.05,(350,4600))+shift(pad((659.3,880,1318.5,1760),1.25,.07,(500,7600)),.16,.8)+[(.1,air(9000,6500,.7,.6,.3),[-120,120],.07,1)],1.6,.42,.018,8500,260),-18)
    o['no']=norm(mix(w,[(0,velvet(120,88,.12,.02),0,1,.2,.6),(.10,velvet(104,72,.16,.02),0,1,.2,.6),(0,air(1800,900,.08,.7,.1),0,.2,1)],.25,.12,.006,3000,200),-19)
    return o
def LIQUID(w):
    def dr(f,a,db): return norm(mix(w,[(0,drop(f,.42,.09,.016),a,1,1),(0,drop(f*2.7,.3,.03,.004),a,.25,1),(0,spark(7500,.7,.8),a,.10,1)],.20,.13,.004,8500,600),db)
    o={'left':dr(980,-55,-28),'right':dr(1110,55,-28),'up':dr(1180,[-28,28],-28),'down':dr(900,[-28,28],-28)}
    o['select']=norm(mix(w,[(0,drop(520,.55,.16,.034),0,1,1),(.036,drop(1040,.45,.12,.022),-60,.5,1),(.060,drop(1560,.4,.10,.016),70,.32,1),(.082,drop(2340,.35,.08,.011),-120,.2,1),(0,velvet(170,84,.16,.025),0,.5,.2,.8),(0,body(2600,20,.3,.006,12000,.04,71),0,.22,1)],.45,.20,.008,9000,450),-18)
    o['back']=norm(mix(w,[(0,drop(1560,-.35,.08,.014),[-110,110],.3,1),(.030,drop(1040,-.35,.10,.02),[-60,60],.45,1),(.062,drop(480,-.3,.17,.036),0,1,1),(.062,velvet(130,70,.15,.03),0,.45,.2,.8)],.40,.18,.008,6500,400),-19)
    o['menu']=norm(mix(w,[(0,air(700,7000,.22,.9,.8),95,.22,1)]+[(.028*i,drop(660*1.19**i,.4,.10,.018),105-16*i,.32+.07*i,1) for i in range(6)]+[(.16,velvet(150,80,.14,.025),20,.35,.2,.8)],.5,.22,.008,9000,450),-19.5)
    o['message']=norm(mix(w,[(0,drop(587.3,.10,.5,.10),-45,.8,1),(.11,drop(880,.08,.6,.13),60,.75,1),(.21,drop(1174.7,.06,.8,.17),-130,.55,1),(0,glass(1174.7,.9,.3,.001),[-30,30],.13,1),(.21,glass(2349.3,1.0,.3,.001),[-100,100],.11,1)],1.3,.38,.016,9000,350),-19)
    o['no']=norm(mix(w,[(0,drop(330,-.3,.09,.02),0,1,1),(.085,drop(280,-.35,.12,.026),0,1,1)],.2,.1,.006,4000,250),-20)
    return o


# ---- the way a TV box does it: a click for moving, one round pop for the rest, higher is forward ----
def pop(f,dur=.09,decay=.016,snap=2.4):
    t=T(dur); ph=glide(f*snap,f,t,.0014); return (np.sin(ph)+.18*np.sin(2*ph))*(1-np.exp(-t/.0004))*np.exp(-(t/decay)**.95)
def tock(seed,base):
    x=body(base,14,.38,.0032,7500,.03,seed); x+=.8*np.pad(pop(base*.42,.03,.0035,1.6),(0,max(0,len(x)-int(R*.03))))[:len(x)]; return x
def TVBOX(w,deep=False):
    v=.18 if deep else .07; room=.42 if deep else .14
    def click(i,base,a): return norm(mix(w,[(0,tock(80,base),a,1,.6)],.08,.04,.002,8000,900),-28)
    o={'left':click(0,2300,-40),'right':click(1,2420,40),'up':click(2,2480,[-28,28]),'down':click(3,2240,[-28,28])}
    def rnd(f,db,lvl=1,verb=room,wet=v,n=1):
        P=[(0,pop(f),0,1,1),(0,tock(81,2600),0,.16,1)]
        if deep: P+=[(0,velvet(f*.32,f*.16,.13,.02),0,.55,.1,.9),(.012,glass(f*2,.30,.3,.001),[-70,70],.12,1),(.006,air(6500,9000,.12,.8,.15),[-110,110],.07,1)]
        return norm(mix(w,P,verb,wet,.006,7500,400),db)
    o['select']=rnd(587.3,-19); o['back']=rnd(493.9,-20)
    o['menu']=norm(mix(w,[(0,pop(493.9),60,.6,1),(.055,pop(659.3),20,1,1),(.055,tock(82,2600),20,.16,1)]+([(0,air(1200,7000,.14,.9,.8),95,.18,1),(.055,velvet(180,95,.12,.02),10,.4,.1,.8)] if deep else []),room,v,.006,7500,400),-20)
    o['message']=norm(mix(w,[(0,pop(587.3,.16,.030),-40,.9,1),(.12,pop(880,.22,.042),50,1,1)]+([(.12,glass(1760,.9,.35,.001),[-120,120],.16,1),(0,velvet(150,98,.25,.03),0,.4,.2,.8)] if deep else []),.9,.24,.012,7000,350),-19)
    o['no']=norm(mix(w,[(0,pop(370,.12,.020,1.7),0,1,1)],.7,.30,.012,4200,300),-21)
    return o
def TVDEEP(w): return TVBOX(w,True)


def nope(w):
    """It cannot be done: two short low knocks."""
    return norm(mix(w, [(0, haptic(150, 16), 0, 1, .2), (.085, haptic(128, 20), 0, 1, .2), (0, spark(2600, 1), 0, .3, .2)], .2, .08), -19)


def write(path, x):
    x = np.concatenate([np.zeros((int(R * .004), x.shape[1])), x])
    data, chans = np.round(np.clip(x, -1, 1) * 32767).astype('<i2').tobytes(), x.shape[1]
    fmt = struct.pack('<HHIIHHHHI', 0xFFFE, chans, R, R * chans * 2, chans * 2, 16, 22, 16, 0x63F if chans == 8 else 0x3) \
        + bytes.fromhex('0100000000001000800000aa00389b71')
    with open(path, 'wb') as fh:
        fh.write(b'RIFF' + struct.pack('<I', 4 + 8 + len(fmt) + 8 + len(data)) + b'WAVEfmt ' + struct.pack('<I', len(fmt)) + fmt
                 + b'data' + struct.pack('<I', len(data)) + data)


if __name__ == '__main__':
    style = {'tv': TVBOX, 'tvdeep': TVDEEP, 'precision': PRECISION, 'cinema': CINEMA, 'liquid': LIQUID, 'halo': HALO, 'glass': GLASS, 'pulse': PULSE, 'aura': AURA}[sys.argv[1] if len(sys.argv) > 1 else STYLE]
    for wide, folder in ((False, 'stereo'), (True, 'around')):
        os.makedirs(os.path.join(OUT, folder), exist_ok=True)
        rng = np.random.default_rng(11)
        made = style(wide)
        made.setdefault('no', nope(wide))
        for name, x in made.items():
            write(os.path.join(OUT, folder, name + '.wav'), x)
            print('{:6s} {:8s} {:5.0f} ms'.format(folder, name, 1000 * len(x) / R))
