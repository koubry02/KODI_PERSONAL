import os, random, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
seed=int(sys.argv[1]); secs=int(sys.argv[2]); R=random.Random(seed)
with sync_playwright() as p:
    b,c,pg=phone(p); pg.goto('http://localhost:8787/'); link(pg); named(pg); pg.wait_for_timeout(800); pg.set_default_timeout(1500)
    end=time.time()+secs; n=0; trail=[]; last=0
    while time.time()<end:
        n+=1; r=R.random()
        try:
            if r<.72:
                got=pg.evaluate("""([a,b])=>{const v=[...document.querySelectorAll('button,a,.now,.cover,input,.votes button')].filter(e=>{if(/Unlink|Lune on GitHub/.test(e.textContent)||e.href)return false;const r=e.getBoundingClientRect();if(r.width<8||r.bottom<0||r.top>innerHeight||r.right<0||r.left>innerWidth)return false;const x=Math.min(innerWidth-2,Math.max(2,r.x+r.width/2)),y=Math.min(innerHeight-2,Math.max(2,r.y+r.height/2));const t=document.elementFromPoint(x,y);return t&&(e===t||e.contains(t)||t.contains(e)&&false)});if(!v.length)return null;const e=v[Math.floor(a*v.length)],r=e.getBoundingClientRect();return [Math.min(innerWidth-2,Math.max(2,r.x+r.width/2)),Math.min(innerHeight-2,Math.max(2,r.y+r.height/2)),(e.getAttribute('aria-label')||e.textContent||e.className).slice(0,30)]}""",[R.random(),R.random()])
                if not got: trail.append('NOTHING'); pg.wait_for_timeout(300)
                else: trail.append(got[2]); pg.touchscreen.tap(got[0],got[1])
            elif r<.82:
                x,y=R.randint(40,360),R.randint(150,700); dx,dy=R.choice([(150,0),(-150,0),(0,-260),(0,260),(80,-220),(-80,-220)]); trail.append('swipe %d,%d'%(dx,dy))
                s=c.new_cdp_session(pg); s.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
                for i in range(1,6): s.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/5,'y':y+dy*i/5}]})
                s.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]}); s.detach()
            elif r<.88 and pg.evaluate("document.activeElement?.matches?.('input')||false"): trail.append('type'); pg.keyboard.type(R.choice(['tide','s','https://www.imdb.com/title/tt0000100/','zzz','Sara']))
            elif r<.90: trail.append('esc'); pg.evaluate("document.activeElement?.blur()")
            elif r<.92: trail.append('reload'); pg.reload(); pg.wait_for_timeout(700)
            elif r<.94: trail.append('drop'); tv('drop')
            elif r<.96: trail.append('nothing plays'); tv('nothing')
            elif r<.97: trail.append('offline'); c.set_offline(True); pg.wait_for_timeout(500); c.set_offline(False)
            pg.wait_for_timeout(R.choice([30,120,350,900]))
            if pg.errs[last:]:
                new=[e for e in pg.errs[last:] if not re.search('404|ERR_INTERNET|WebSocket|Failed to load|ERR_',e)]; last=len(pg.errs)
                if new: print('ERR',new[:2],trail[-6:])
            if n%25==0:
                odd=pg.evaluate("""()=>{const a=document.querySelector('#app').getBoundingClientRect();const o=[];if(Math.abs(a.top)>1||scrollY)o.push('slipped '+a.top+' '+scrollY);if(document.querySelectorAll('.veil').length>2)o.push('veils '+document.querySelectorAll('.veil').length);if(document.querySelectorAll('.tab.here,.screen').length<1)o.push('blank');if(document.querySelectorAll('.say').length>1)o.push('pills');return o}""")
                if odd: print('ODD',odd,trail[-8:]); pg.screenshot(path='/tmp/lune_shots/odd%d-%d.png'%(seed,n))
        except Exception as e:
            t=str(e).split('\n')[0]
            if 'Timeout' in t or 'navigat' in t or 'destroyed' in t: pg.wait_for_timeout(300)
            else: print('EXC',t,trail[-5:])
    # can one still get home?
    for _ in range(45):
        if pg.evaluate("!!document.querySelector('.match,.page,.veil.in,.camera')"):
            pg.evaluate("window.lune.back()"); pg.wait_for_timeout(450)
    pg.wait_for_timeout(500); left=pg.evaluate("document.querySelectorAll('.match,.page,.veil,.sheet').length"); print('steps',n,'left over',left, 'nothing to tap', trail.count('NOTHING')); b.close()
