#!/usr/bin/env python3
"""Lune's mark, drawn once and used everywhere: the phone app's icon and opening
picture for each iPhone, Android's icon, and the TV's start and loading moon.
Needs Chrome and playwright:  python3 phone/tools/draw.py"""
import os, sys, io
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, '..', 'app')
DROID = os.path.join(HERE, '..', 'android', 'app', 'src', 'main', 'res')

DEFS = '''<defs>
<radialGradient id="m" cx=".38" cy=".32" r=".8"><stop offset="0" stop-color="#fffdf4"/><stop offset=".55" stop-color="#f6ead0"/><stop offset="1" stop-color="#dcc79c"/></radialGradient>
<radialGradient id="g"><stop offset=".34" stop-color="#ffe9bd" stop-opacity=".42"/><stop offset=".62" stop-color="#ffdfa8" stop-opacity=".12"/><stop offset="1" stop-color="#ffdfa8" stop-opacity="0"/></radialGradient>
<linearGradient id="s" x2="0" y2="1"><stop offset="0" stop-color="#070b1c"/><stop offset=".55" stop-color="#1a2447"/><stop offset="1" stop-color="#39406b"/></linearGradient>
<linearGradient id="h" x2="0" y2="1"><stop offset="0" stop-color="#141a33"/><stop offset="1" stop-color="#0a0e20"/></linearGradient>
<filter id="b"><feGaussianBlur stdDeviation="1.1"/></filter>
</defs>'''
GLOW = '<circle cx="100" cy="88" r="112" fill="url(#g)"/>'
MOON = ('<circle cx="100" cy="88" r="46" fill="url(#m)"/><g fill="#b79f6e" opacity=".2" filter="url(#b)"><circle cx="82" cy="78" r="9"/>'
        '<circle cx="116" cy="70" r="5.5"/><circle cx="108" cy="96" r="11"/><circle cx="128" cy="92" r="4"/><circle cx="90" cy="60" r="3.5"/></g>')
FAR = '<path d="M-80 142C-40 142-10 112 34 112S96 140 140 138S230 114 290 104V290H-80Z" fill="url(#h)"/>'
NEAR = '<path d="M-80 162C-40 152-10 141 40 142S124 166 168 162S240 144 290 138V290H-80Z" fill="#000"/>'
BLACK = '<path d="M-80 134Q-20 110 26 107T104 114T200 113T290 104V290H-80Z" fill="#000"/>'


def svg(body, box='0 0 200 200', back=''):
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" width="100%%" height="100%%">%s%s%s</svg>' % (box, DEFS, back, body)


SKY = '<rect x="-60" y="-60" width="320" height="320" fill="url(#s)"/>'
ICON = svg(GLOW + MOON + FAR + NEAR, back=SKY)
FRONT = svg(GLOW + MOON + FAR + NEAR, box='-30 -30 260 260', back=SKY)       # Android cuts the edges off
MARK = svg(GLOW + MOON + BLACK, box='-40 -52 280 280')                                              # on black
FLAT = svg('<mask id="k"><path d="M0 0H200V200H0z" fill="#fff"/><path d="M36 142Q78 114 108 129T166 126V200H36z" fill="#000"/></mask><circle cx="100" cy="88" r="42" fill="#fff" mask="url(#k)"/>'
           '<path d="M46 142Q78 120 108 136T156 134" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round"/>', box='-30 -30 260 260')

PHONES = sorted({(1320, 2868, 3), (1290, 2796, 3), (1260, 2736, 3), (1206, 2622, 3), (1179, 2556, 3), (1284, 2778, 3), (1170, 2532, 3),
                 (1125, 2436, 3), (1242, 2688, 3), (828, 1792, 2), (750, 1334, 2), (1242, 2208, 3), (1488, 2266, 2), (1640, 2360, 2),
                 (1620, 2160, 2), (1668, 2388, 2), (2048, 2732, 2)})


BRAND = os.path.join(HERE, '..', '..', 'src', 'service.kodipersonal.setup')


def tv(draw):
    """The TV: the moon rises when Kodi starts, and goes through its phases while something loads."""
    folder = os.path.join(BRAND, 'resources', 'branding')
    moon = draw(svg(GLOW + MOON, box='-40 -52 280 280'), 560)
    hill = draw(svg(BLACK.replace('V290', 'V400'), box='-40 -52 280 350'), 560, 700)
    moon.save(folder + '/moon.png')
    hill.save(folder + '/hill.png')
    first = Image.new('RGBA', (1920, 1080), 'black')            # what Kodi shows first: the moon still low
    first.alpha_composite(moon, (680, 260 + 76))
    first.alpha_composite(hill, (680, 260))
    first.convert('RGB').save(folder + '/splash.png')
    draw(ICON, 512, back='#000', out=os.path.join(BRAND, 'icon.png'))

    import numpy as np
    big, size, count = 4, 96, 30
    n = size * big
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    disc, frames = x * x + y * y < .92 ** 2, []
    face = np.asarray(draw(svg(MOON, box='50 38 100 100'), n))[..., :3].astype(float)
    for i in range(count):
        turn = 2 * np.pi * i / count                            # 0: new moon, half way: full
        edge = np.cos(turn) * np.sqrt(np.clip(.92 ** 2 - y * y, 0, 1))
        lit = (x > edge) if turn < np.pi else (x < -edge)
        alpha = np.where(disc, np.where(lit, 255., 30.), 0.)
        frame = np.dstack([face, alpha])
        frame[..., :3] *= alpha[..., None] / 255
        small = frame.reshape(size, big, size, big, 4).mean((1, 3))
        small[..., :3] /= np.maximum(small[..., 3:], 1) / 255
        frames.append(Image.fromarray(np.clip(small, 0, 255).astype('uint8'), 'RGBA'))
    frames[0].save(folder + '/moon.apng', save_all=True, append_images=frames[1:], duration=62, loop=0, disposal=1, blend=0)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        page = b.new_page()

        def draw(what, w, h=None, size=None, back='transparent', out=None, palette=False):
            h, size = h or w, size or w
            page.set_viewport_size({'width': w, 'height': h})
            page.set_content('<body style="margin:0;background:%s;width:%dpx;height:%dpx;display:grid;place-items:center"><div style="width:%dpx;height:%dpx">%s</div>' % (back, w, h, size, size, what))
            data = page.screenshot(omit_background=back == 'transparent')
            image = Image.open(io.BytesIO(data))
            if back != 'transparent':
                image = image.convert('RGB')
            if palette:
                image = image.quantize(192, dither=Image.Dither.FLOYDSTEINBERG)
            if out:
                os.makedirs(os.path.dirname(out), exist_ok=True)
                image.save(out)
            return image

        icons = os.path.join(APP, 'icons')
        draw(ICON, 512, back='#000', out=icons + '/icon-512.png')
        draw(ICON, 192, back='#000', out=icons + '/icon-192.png')
        draw(ICON, 180, back='#000', out=icons + '/apple.png')
        draw(FRONT, 512, back='#000', out=icons + '/mask-512.png')
        draw(FLAT, 96, out=icons + '/badge.png')
        open(icons + '/splash.svg', 'w').write(MARK.replace('width="100%" height="100%"', 'width="280" height="280"'))
        links = []
        for w, h, r in PHONES:
            name = 'splash/%dx%d.png' % (w, h)
            draw(MARK, w, h, size=280 * r, back='#000', out=os.path.join(APP, name), palette=True)
            links.append('<link rel="apple-touch-startup-image" media="(device-width: %dpx) and (device-height: %dpx) and (-webkit-device-pixel-ratio: %d) and (orientation: portrait)" href="%s">' % (w // r, h // r, r, name))
        page_file = os.path.join(APP, 'index.html')
        text = open(page_file).read()
        a, z = text.index('<!-- splash -->'), text.index('<link rel="preload"')
        open(page_file, 'w').write(text[:a] + '<!-- splash -->\n' + '\n'.join(links) + '\n' + text[z:])
        for name, px in (('mdpi', 108), ('hdpi', 162), ('xhdpi', 216), ('xxhdpi', 324), ('xxxhdpi', 432)):
            draw(FRONT, px, back='#000', out=os.path.join(DROID, 'mipmap-' + name, 'ic_front.png'))
            draw(FLAT, px, out=os.path.join(DROID, 'mipmap-' + name, 'ic_flat.png'))
            draw(MARK, px * 288 // 108, size=px * 288 * 7 // 1080, out=os.path.join(DROID, 'drawable-' + name, 'splash_moon.png'))
            draw(svg(FLAT.split('</defs>')[1][:-6], box='38 32 126 126'), px * 24 // 108, out=os.path.join(DROID, 'drawable-' + name, 'ic_note.png'))
        tv(draw)
        b.close()


if __name__ == '__main__':
    main()
