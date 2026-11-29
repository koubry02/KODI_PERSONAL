exec(open('common2.py').read())
states=[('Default: where you are is underlined',dict(active='For You')),
        ('Moving along the tabs: the tab under focus turns white',dict(active='Movies',tab_focus=True)),
        ('On search',dict(active='Movies',icon_focus='search')),
        ('On Aerial',dict(active='Movies',icon_focus='aerial')),
        ('On Settings: Options (accounts, playback, sources, phone remote)',dict(active='Movies',icon_focus='settings')),
        ('Something playing in the background: Y opens it, View stops it',dict(active='Series',now_playing='How tides really work'))]
out=Image.new('RGBA',(W,H),(8,9,9,255)); d=BD(out); y=24
for lab,kw in states:
    strip=glow_bg(hue(3),strength=0.35).crop((0,0,W,H)); header(strip,**kw)
    s=strip.crop((0,20,W,130)); out.alpha_composite(s,(0,y+40))
    d.text((110,y),lab,font=font('m',24),fill=(255,255,255,150)); y+=172
out.convert('RGB').save('topbar_spec.jpg',quality=92); print('ok')
