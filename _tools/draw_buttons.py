#!/usr/bin/env python3
"""Draws the button glyphs (A, B, X, Y, View, Menu) for the button bar: a
see-through tinted circle, a thin ring and a bright letter, centred by its ink.
Needs: pip install cairocffi fonttools"""
import os

import cairocffi as cairo
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src',
                   'service.kodipersonal.setup', 'resources')
FONT = TTFont(os.path.join(RES, 'skinassets', 'fonts', 'PlusJakartaSans-Bold.ttf'))
SIZE = 128
COLOURS = {'a': (.45, .84, .36), 'b': (1.0, .42, .38), 'x': (.40, .70, 1.0), 'y': (1.0, .80, .28),
           'view': (.92, .92, .94), 'menu': (.92, .92, .94)}


def letter(c, char):
    glyphs = FONT.getGlyphSet()
    glyph = glyphs[FONT.getBestCmap()[ord(char)]]
    box = BoundsPen(glyphs)
    glyph.draw(box)
    x0, y0, x1, y1 = box.bounds
    k = SIZE * .43 / (y1 - y0)
    pen = DecomposingRecordingPen(glyphs)
    glyph.draw(pen)
    c.save()
    c.translate(SIZE / 2, SIZE / 2)
    c.scale(k, -k)
    c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
    at = (0, 0)
    for op, pts in pen.value:
        if op == 'moveTo':
            c.move_to(*pts[0]); at = pts[0]
        elif op == 'lineTo':
            c.line_to(*pts[0]); at = pts[0]
        elif op == 'curveTo':
            c.curve_to(*[v for p in pts for v in p]); at = pts[-1]
        elif op == 'qCurveTo':
            off = list(pts[:-1])
            for i, q in enumerate(off):
                end = pts[-1] if i == len(off) - 1 else ((q[0] + off[i + 1][0]) / 2, (q[1] + off[i + 1][1]) / 2)
                c.curve_to(at[0] + 2 / 3 * (q[0] - at[0]), at[1] + 2 / 3 * (q[1] - at[1]),
                           end[0] + 2 / 3 * (q[0] - end[0]), end[1] + 2 / 3 * (q[1] - end[1]), *end)
                at = end
        else:
            c.close_path()
    c.restore()
    c.fill()


def symbol(c, name):
    c.set_line_width(SIZE * .055)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    if name == 'menu':
        for y in (.37, .5, .63):
            c.move_to(SIZE * .33, SIZE * y); c.line_to(SIZE * .67, SIZE * y)
    else:
        c.rectangle(SIZE * .30, SIZE * .30, SIZE * .26, SIZE * .26)
        c.rectangle(SIZE * .44, SIZE * .44, SIZE * .26, SIZE * .26)
    c.stroke()


for name, rgb in COLOURS.items():
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
    c = cairo.Context(surface)
    c.arc(SIZE / 2, SIZE / 2, SIZE / 2 - 4, 0, 7)
    c.set_source_rgba(*[v * .22 for v in rgb], .55)      # dark glass, so it reads on bright pictures
    c.fill_preserve()
    c.set_source_rgba(*rgb, .16)
    c.fill_preserve()
    c.set_source_rgba(*rgb, .62)
    c.set_line_width(5)
    c.stroke()
    c.set_source_rgba(*rgb, .96)
    letter(c, name.upper()) if len(name) == 1 else symbol(c, name)
    for folder, prefix in ((('hints', 'glass'), ''), (('skins', 'Default', 'media', 'kp'), 'glass_')):
        out = os.path.join(RES, *folder)
        os.makedirs(out, exist_ok=True)
        surface.write_to_png(os.path.join(out, prefix + name + '.png'))
