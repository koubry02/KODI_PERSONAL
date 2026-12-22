#!/usr/bin/env python3
"""Draws the build's own line icons for the top bar (white, one stroke width,
round ends, 192 px): search, screensaver, settings and the weather.
Needs: pip install cairocffi"""
import math
import os

import cairocffi as cairo

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'service.kodipersonal.setup',
                   'resources', 'skins', 'Default', 'media', 'kp', 'top')
SIZE, UNIT = 192, 24            # drawn on a 24 x 24 grid
STROKE = 1.55


def icon(name, draw):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
    c = cairo.Context(surface)
    c.scale(SIZE / UNIT, SIZE / UNIT)
    c.set_source_rgb(1, 1, 1)
    c.set_line_width(STROKE)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    draw(c)
    surface.write_to_png(os.path.join(OUT, name + '.png'))


def line(c, *points):
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.stroke()


def circle(c, x, y, r):
    c.new_sub_path()
    c.arc(x, y, r, 0, 2 * math.pi)
    c.stroke()


def search(c):
    circle(c, 10.5, 10.5, 6.5)
    line(c, (15.3, 15.3), (20.3, 20.3))


def aerial(c):                  # a landscape: frame, hills, sun
    x, y, w, h, r = 3, 4.5, 18, 15, 3
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()
    c.stroke()
    line(c, (3.6, 16.6), (8.6, 11.4), (12.6, 15.4), (15, 13), (20.4, 18))
    circle(c, 15.6, 8.8, 1.25)


def settings(c):                # three sliders
    for y, knob in ((6, 15.5), (12, 8.5), (18, 14)):
        line(c, (3.5, y), (knob - 2.3, y))
        line(c, (knob + 2.3, y), (20.5, y))
        circle(c, knob, y, 2.3)


def cloud(c, dx=0.0, dy=0.0):
    c.save()
    c.translate(dx, dy)
    c.new_sub_path()
    c.arc(7.4, 14.4, 3.8, math.pi / 2, 1.5 * math.pi)
    c.arc(12, 10.6, 4.7, 1.06 * math.pi, 1.86 * math.pi)
    c.arc(16.8, 14.6, 3.6, 1.55 * math.pi, 0.5 * math.pi)
    c.close_path()
    c.stroke()
    c.restore()


def rays(c, x, y, inner, outer, angles):
    for a in angles:
        a = math.radians(a)
        line(c, (x + inner * math.cos(a), y + inner * math.sin(a)), (x + outer * math.cos(a), y + outer * math.sin(a)))


def sun(c):
    circle(c, 12, 12, 4.2)
    rays(c, 12, 12, 7.2, 9.2, range(0, 360, 45))


def moon(c):
    c.new_sub_path()
    c.arc(12, 12, 8, math.radians(-10), math.radians(-80))
    c.arc_negative(15.6, 8.4, 4.6, math.radians(-125), math.radians(35))
    c.close_path()
    c.stroke()


def partly(c):
    c.new_sub_path()
    c.arc(15.6, 8.2, 3.3, math.radians(-175), math.radians(60))
    c.stroke()
    rays(c, 15.6, 8.2, 5.4, 6.9, (-135, -90, -45, 0, 45))
    c.save()
    c.translate(-0.6, 5.0)
    c.scale(0.86, 0.86)
    c.set_line_width(STROKE / 0.86)
    cloud(c)
    c.restore()


def rain(c):
    cloud(c, 0, -3.4)
    for x in (8, 12, 16):
        line(c, (x, 18.4), (x - 1, 21))


def snow(c):
    cloud(c, 0, -3.4)
    for x, y in ((8, 18.8), (12, 20.8), (16, 18.8)):
        line(c, (x, y), (x, y + 0.01))


def storm(c):
    cloud(c, 0, -3.4)
    line(c, (12.8, 15.6), (10.6, 18.6), (13.2, 18.6), (11.2, 21.6))


def fog(c):
    line(c, (6, 7), (18, 7))
    line(c, (3.5, 12), (20.5, 12))
    line(c, (6, 17), (18, 17))


def disc(c):                    # button and focus shape
    c.arc(12, 12, 12, 0, 2 * math.pi)
    c.fill()


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in (search, aerial, settings, cloud, sun, moon, partly, rain, snow, storm, fog, disc):
        icon(f.__name__, f)
