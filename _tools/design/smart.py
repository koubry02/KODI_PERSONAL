exec(open('cinema.py').read().split("S=[]")[0])
SC=['8.1','7.9','7.6','8.4','7.7','7.5','8.0','7.8']
def discover():
    b=glow_bg(hue(2)); header(b,active='Discover')
    chips(b,150,['For you','Action','Sci-Fi','Drama','Comedy','Thriller','Animation','Documentary','French cinema','Surprise me'],'Sci-Fi')
    d=BD(b); d.text((110,270),'Red Meridian',font=font('b',80),fill='white')
    d.text((113,372),'Movie · 2026 · 2h 08m · Sci-Fi',font=font('m',28),fill=(255,255,255,190))
    badges(b,113,420,[('imdb','8.1'),('rt','92%'),('aud','88%'),('mc','78')])
    d.text((113,476),'A cartographer finds a line on the map that no one drew.',font=font('r',26),fill=(255,255,255,150))
    review_line(b,113,524,'3.2k','cartographer','Smart, strange and gorgeous. Best sci-fi of the year.')
    rowtitle(b,110,580,'Sci-Fi   ·   best rated on IMDb')
    d.text((1810,578),'Sort: IMDb  ·  Hide watched',font=font('m',22),fill=(255,255,255,120),anchor='ra')
    x=110
    for k in range(8):
        card(b,x,630,190,285,2+k,focus=(k==0),r=12); poster_badge(b,x,630,190,285,SC[k]); x+=220
    peek(b,'Below:   Because you watched Interstellar   ·   Trending   ·   New this week   ·   Hidden gems (IMDb 7.5+, few votes)')
    hints(b,style='none'); return b
def details():
    b=Image.new('RGBA',(W,H),(0,0,0,255))
    tr=art(1920,1080,3).resize((1920,1080)).filter(ImageFilter.GaussianBlur(2)).convert('RGBA')
    shade=Image.new('L',(W,H)); sd=ImageDraw.Draw(shade)
    for x in range(W): sd.line([x,0,x,H],fill=int(255*min(1,max(0,(x-500)/1100))*0.8))
    tr.putalpha(shade); b.alpha_composite(tr)
    v=Image.new('RGBA',(W,H),(0,0,0,0)); vd=ImageDraw.Draw(v)
    for y in range(560,H): vd.line([0,y,W,y],fill=(0,0,0,int(255*min(1,(y-560)/260))))
    b.alpha_composite(v)
    d=BD(b)
    d.rounded_rectangle([1560,60,1810,104],radius=22,fill=(0,0,0,150)); d.text((1685,82),'Trailer playing  ·  muted',font=font('m',20),fill=(255,255,255,210),anchor='mm')
    d.text((110,110),'Glass Coast',font=font('b',88),fill='white')
    d.text((113,218),'Movie · 2025 · 1h 54m · Drama · 4K · Atmos',font=font('m',28),fill=(255,255,255,190))
    badges(b,113,266,[('imdb','7.8'),('rt','91%'),('aud','86%'),('mc','74'),('trakt','82%')])
    d.text((113,334),'Two sisters return to the house the tide is slowly\ntaking back, and find their mother kept every letter.',font=font('r',27),fill=(255,255,255,165),spacing=10)
    bx=113
    for i,(t) in enumerate(['▶  Play','Trailer','+ Watchlist','Rate']):
        w=d.textlength(t,font=font('s',26))+56
        d.rounded_rectangle([bx,440,bx+w,500],radius=30,fill=(255,255,255,240) if i==0 else (255,255,255,28),outline=None if i==0 else (255,255,255,70),width=2)
        d.text((bx+w/2,470),t,font=font('s',26),fill=(0,0,0,255) if i==0 else (255,255,255,230),anchor='mm'); bx+=w+16
    rowtitle(b,110,590,'Top reviews   ·   most liked on Trakt')
    R=[('mara_k','♥ 1.4k','9/10','The quietest film of the year and the\none I keep thinking about. The last\ntwenty minutes are perfect.'),
       ('filmnotes','♥ 982','8/10','Slow on purpose. The sound design\ndoes half the storytelling; watch it\nwith a good system.'),
       ('nightowl','♥ 640','7/10','Beautiful but uneven. The second act\ndrifts, the ending more than earns\nit back.')]
    x=110
    for i,(u,l,r,t) in enumerate(R):
        d.rounded_rectangle([x,645,x+540,885],radius=16,fill=(255,255,255,34 if i==0 else 18),outline=(255,255,255,235) if i==0 else None,width=3 if i==0 else 0)
        d.text((x+28,672),u,font=font('s',25),fill='white'); d.text((x+512,674),l+'   '+r,font=font('m',22),fill=(255,255,255,150),anchor='ra')
        d.text((x+28,722),t,font=font('r',23),fill=(255,255,255,170),spacing=10); x+=570
    peek(b,'Below:   Trailers and teasers   ·   Cast   ·   More like this   ·   Collection')
    hints(b,style='none'); return b
def reviews():
    b=glow_bg(hue(3),strength=0.4); header(b,active='Movies')
    d=BD(b)
    d.text((110,160),'Glass Coast  ·  Reviews',font=font('b',54),fill='white')
    chips(b,250,['Most liked','Newest','Highest rated','Critics (TMDb)'],'Most liked')
    big=('mara_k','♥ 1.4k  ·  9/10','The quietest film of the year and the one I keep thinking about. The two leads never\nexplain what happened between them; the film trusts you to read it in the silences.\nThe last twenty minutes are perfect.')
    d.rounded_rectangle([110,340,1810,560],radius=18,fill=(255,255,255,34),outline=(255,255,255,235),width=3)
    d.text((145,370),big[0],font=font('s',28),fill='white'); d.text((1775,372),big[1],font=font('m',24),fill=(255,255,255,170),anchor='ra')
    d.text((145,425),big[2],font=font('r',25),fill=(255,255,255,180),spacing=12)
    y=590
    for u,m,t in [('filmnotes','♥ 982  ·  8/10','Slow on purpose. The sound design does half the storytelling; watch it with a good system.'),
                  ('nightowl','♥ 640  ·  7/10','Beautiful but uneven. The second act drifts, the ending more than earns it back.'),
                  ('spoilers_hidden','♥ 512  ·  Spoiler','Contains spoilers. Press A to reveal.')]:
        d.rounded_rectangle([110,y,1810,y+110],radius=16,fill=(255,255,255,16))
        d.text((145,y+20),u,font=font('s',25),fill=(255,255,255,230)); d.text((1775,y+22),m,font=font('m',22),fill=(255,255,255,140),anchor='ra')
        d.text((145,y+62),t,font=font('r',23),fill=(255,255,255,150)); y+=126
    hints(b,style='none'); return b
discover().convert('RGB').save('smart_discover.jpg',quality=92)
details().convert('RGB').save('smart_details.jpg',quality=92)
reviews().convert('RGB').save('smart_reviews.jpg',quality=92)
print('ok')
