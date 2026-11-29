from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit, ImageReader
FD='/home/claude/kodi_personal/src/resource.font.thoughtstream/resources/'
pdfmetrics.registerFont(TTFont('Inter',FD+'Inter-Regular.ttf'))
pdfmetrics.registerFont(TTFont('InterSB',FD+'Inter-SemiBold.ttf'))
W,H=1280,720
BG=HexColor('#0c0e0d'); FG=HexColor('#ededed'); DIM=HexColor('#9aa29c'); ACC=HexColor('#3fae49')
c=canvas.Canvas('/tmp/design/kodi_home_design_proposals.pdf',pagesize=(W,H))
c.setTitle('Kodi Xbox home: design proposals')
def page(): c.setFillColor(BG); c.rect(0,0,W,H,fill=1,stroke=0)
def title(t,sub=None):
    c.setFillColor(FG); c.setFont('InterSB',34); c.drawString(64,H-86,t)
    if sub: c.setFillColor(DIM); c.setFont('Inter',17); c.drawString(64,H-118,sub)
def lines(x,y,items,size=17,lead=1.55,col=FG,width=520):
    c.setFont('Inter',size)
    for it in items:
        for j,p in enumerate(simpleSplit(it,'Inter',size,width-22)):
            if j==0: c.setFillColor(ACC); c.circle(x+5,y+size*0.33,3.2,fill=1,stroke=0)
            c.setFillColor(col); c.setFont('Inter',size); c.drawString(x+22,y,p); y-=size*lead
        y-=size*0.45
    return y
def img(path,x,y,w):
    ir=ImageReader(path); iw,ih=ir.getSize(); h=w*ih/iw; c.drawImage(ir,x,y-h,w,h); return h
def footer(n):
    c.setFillColor(DIM); c.setFont('Inter',12); c.drawRightString(W-64,32,'KODI_PERSONAL Xbox  ·  home design proposals  ·  %d'%n)
page(); c.setFillColor(FG); c.setFont('InterSB',52); c.drawString(64,H-200,'A calmer home screen')
c.setFillColor(DIM); c.setFont('Inter',22); c.drawString(64,H-240,'Three layout options for Kodi on your Xbox, plus a lighter button bar')
lines(64,H-320,['For You becomes the first screen: what you are watching, nothing else.','At most three rows per tab, larger cards, more space between them.','The button bar becomes see-through and still hides after a few seconds.','Pick A, B or C (or mix), and I apply it to the build.'],size=20,width=760)
c.setFillColor(DIM); c.setFont('InterSB',15); c.drawString(64,150,'Principles behind the proposals')
lines(64,120,['Amazon Fire TV guidelines: a TV screen needs simplicity and clarity, with low information density.','Microsoft (Xbox) 10-foot guidance: make focus clear and unmistakable, and give the shortest path to what people want.','Apple TV: content first, with Continue Watching at the top in the order you are most likely to watch.'],size=13,col=DIM,width=1150)
footer(1); c.showPage()
designs=[('A  ·  Calm (recommended)','design_a.jpg','The focused title is introduced at the top with its art fading in on the right; two rows below.',
  ['Top: title, episode and time left for the focused card, short plot (2 lines).','Rows: Continue Watching (large, with progress), Up Next. Watchlist is one press down.','Feels like the Xbox and Apple TV apps; the most information without clutter.']),
 ('B  ·  Cinema','design_b.jpg','The focused title fills the screen; one row of cards at the bottom.',
  ['Most immersive and the most minimal: one row visible at a time.','Background art changes as you move along the row.','Heavier on memory (full-screen art on every move) and needs real fanart for every title.','Up Next and Watchlist sit below, reached by pressing Down.']),
 ('C  ·  Shelves','design_c.jpg','No hero; two generous shelves with large cards and clear spacing.',
  ['Lightest and fastest: no big artwork, just the dark background.','Continue Watching as big landscape cards, Up Next as posters.','Closest to what you have now, with half the rows and twice the space.','Good if you prefer seeing more titles at once.'])]
for i,(t,f,sub,pts) in enumerate(designs):
    page(); title(t,sub); h=img('/tmp/design/'+f,64,H-140,760)
    c.setFillColor(DIM); c.setFont('Inter',12); c.drawString(64,H-162-h,'Mockup with placeholder artwork and invented titles. Real screens use your posters and fanart.')
    lines(860,H-170,pts,size=16,width=360); footer(i+2); c.showPage()
page(); title('Button bar','Same buttons, much quieter. It still hides after 8 seconds without input.')
img('/tmp/design/hints_compare.jpg',64,H-140,600)
lines(720,H-170,['Proposed: 25% black pill with a faint outline, so the art shows through.','Only A, B and X; Y and Menu appear while something plays.','Alternative: no pill at all, just the coloured buttons and labels.'],size=16,width=480)
footer(5); c.showPage()
page(); title('What each tab shows','Three rows at most. Everything else is one press away in Search.')
rows=[('For You (first)','Continue Watching · Up Next · Watchlist'),('Discover','Trending Movies · Trending Series · Recommended for You'),('Movies','Trending · Sci-Fi · Top Rated'),('Series','Trending · Sci-Fi and Fantasy · Top Rated'),('YouTube','Subscriptions · Recommended'),('Live TV','Channels and guide (unchanged)')]
y=H-190
for tab,r in rows:
    c.setFillColor(HexColor('#1a1e1c')); c.roundRect(64,y-22,1152,52,10,fill=1,stroke=0)
    c.setFillColor(FG); c.setFont('InterSB',19); c.drawString(88,y-2,tab)
    c.setFillColor(DIM); c.setFont('Inter',18); c.drawString(380,y-2,r); y-=68
c.setFillColor(DIM); c.setFont('Inter',14); c.drawString(64,y-10,'Removed: New on Streaming rows, Mystery rows, YouTube History and Watch Later, the second recommendation row.')
footer(6); c.showPage()
page(); title('What to expect on the Xbox')
lines(64,H-170,['The skin (Arctic Fuse 3) draws the real screens. The mockups show layout, spacing and hierarchy; fonts, corner radius and exact sizes follow the skin.',
 'The row changes and the button bar are fully in the build\'s control. The top area in A and the full-screen art in B depend on what the skin offers; I will check its options before building and tell you if anything has to differ.',
 'Fewer rows also means less artwork in memory, so the home screen loads faster on the Xbox.',
 'Tell me A, B or C (or "A, but..."), and the button bar style. I update the build and you restart Kodi twice.'],size=19,width=1100)
footer(7); c.showPage(); c.save(); print('ok')
