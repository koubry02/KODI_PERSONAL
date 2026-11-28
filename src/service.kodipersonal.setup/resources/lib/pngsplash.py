# -*- coding: utf-8 -*-
# Startup splash builder, pure Python (no PIL on Kodi for Xbox).
#
# Kodi draws special://home/media/splash.png (or .jpg) stretched to fill the
# screen while keeping its aspect ratio (CAspectRatio::AR_SCALE), so a square
# logo on its own would be blown up and cropped. This module takes any PNG logo
# and centres it on a black 16:9 canvas, logo height about 22 percent of the
# screen, and writes that canvas as an RGB PNG. Transparent parts of the logo
# become black.
#
# Supported input: non-interlaced PNG, any colour type (grey, RGB, palette, grey
# with alpha, RGBA), bit depth 1, 2, 4, 8 or 16. Large logos are box-averaged
# down so the logo is at most MAX_LOGO pixels tall, which keeps the canvas small.

import math
import struct
import zlib

PNG_SIG = b'\x89PNG\r\n\x1a\n'
LOGO_FRACTION = 0.22   # logo height as a share of the screen height
MAX_LOGO = 400         # logo pixels tall after downscaling; 400 / 0.22 = 1818 canvas rows


class PngError(Exception):
    pass


def _chunks(data):
    if data[:8] != PNG_SIG:
        raise PngError('not a PNG file')
    pos = 8
    while pos + 8 <= len(data):
        length, ctype = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        yield ctype, body
        pos += 12 + length
        if ctype == b'IEND':
            return


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode(data):
    # Returns (width, height, rows) where rows is a list of bytearrays of RGBA.
    width = height = depth = ctype = None
    interlace = 0
    palette, trns, idat = None, None, []
    for kind, body in _chunks(data):
        if kind == b'IHDR':
            width, height, depth, ctype, _comp, _filt, interlace = struct.unpack('>IIBBBBB', body)
        elif kind == b'PLTE':
            palette = body
        elif kind == b'tRNS':
            trns = body
        elif kind == b'IDAT':
            idat.append(body)
    if width is None:
        raise PngError('missing IHDR')
    if interlace:
        raise PngError('interlaced PNG is not supported; save it without interlacing')
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None:
        raise PngError('unknown colour type {}'.format(ctype))
    raw = zlib.decompress(b''.join(idat))
    bits_pp = channels * depth
    stride = (width * bits_pp + 7) // 8
    bpp = max(1, bits_pp // 8)
    rows, prev, pos = [], bytearray(stride), 0
    for _y in range(height):
        ftype = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                upleft = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, prev[i], upleft)) & 0xFF
        elif ftype != 0:
            raise PngError('bad filter type {}'.format(ftype))
        rows.append(_to_rgba(line, width, depth, ctype, palette, trns))
        prev = line
    return width, height, rows


def _samples(line, width, depth, channels):
    count = width * channels
    if depth == 8:
        return list(line[:count])
    if depth == 16:
        return [line[i] for i in range(0, count * 2, 2)]  # keep the high byte
    out, mask = [], (1 << depth) - 1
    for byte in line:
        for shift in range(8 - depth, -1, -depth):
            out.append((byte >> shift) & mask)
            if len(out) == count:
                return out
    return out


def _to_rgba(line, width, depth, ctype, palette, trns):
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    s = _samples(line, width, depth, channels)
    out = bytearray(width * 4)
    if ctype == 3:
        if palette is None:
            raise PngError('palette image without PLTE')
        alpha = trns or b''
        for x in range(width):
            idx = s[x]
            out[4 * x:4 * x + 3] = palette[3 * idx:3 * idx + 3]
            out[4 * x + 3] = alpha[idx] if idx < len(alpha) else 255
        return out
    scale = 255 // ((1 << min(depth, 8)) - 1) if depth < 8 else 1
    if ctype == 0:
        key = struct.unpack('>H', trns)[0] if trns and len(trns) >= 2 else None
        for x in range(width):
            v = s[x] * scale
            out[4 * x:4 * x + 4] = bytes((v, v, v, 0 if key is not None and s[x] == key else 255))
    elif ctype == 4:
        for x in range(width):
            v = s[2 * x]
            out[4 * x:4 * x + 4] = bytes((v, v, v, s[2 * x + 1]))
    elif ctype == 2:
        for x in range(width):
            out[4 * x:4 * x + 3] = bytes(s[3 * x:3 * x + 3])
            out[4 * x + 3] = 255
    else:  # 6
        out[:] = bytes(s[:width * 4])
    return out


def _over_black(rows):
    # RGBA rows -> RGB rows, composited over black.
    out = []
    for row in rows:
        n = len(row) // 4
        rgb = bytearray(n * 3)
        for x in range(n):
            a = row[4 * x + 3]
            if a == 255:
                rgb[3 * x:3 * x + 3] = row[4 * x:4 * x + 3]
            elif a:
                rgb[3 * x] = row[4 * x] * a // 255
                rgb[3 * x + 1] = row[4 * x + 1] * a // 255
                rgb[3 * x + 2] = row[4 * x + 2] * a // 255
        out.append(rgb)
    return out


def _shrink(rows, width, height, factor):
    # Box-average RGB rows down by an integer factor.
    nw, nh = width // factor, height // factor
    area = factor * factor
    out = []
    for ny in range(nh):
        src = rows[ny * factor:(ny + 1) * factor]
        line = bytearray(nw * 3)
        for nx in range(nw):
            x0 = nx * factor * 3
            for c in range(3):
                total = 0
                for r in src:
                    total += sum(r[x0 + c:x0 + factor * 3:3])
                line[3 * nx + c] = total // area
        out.append(line)
    return out, nw, nh


def _chunk(kind, body):
    return (struct.pack('>I', len(body)) + kind + body +
            struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF))


def build_splash(logo_png):
    # Returns PNG bytes: the logo centred on a black 16:9 canvas.
    width, height, rows = decode(logo_png)
    rgb = _over_black(rows)
    if height > MAX_LOGO:
        rgb, width, height = _shrink(rgb, width, height, int(math.ceil(height / float(MAX_LOGO))))
    canvas_h = int(round(height / LOGO_FRACTION))
    canvas_w = int(round(canvas_h * 16 / 9.0))
    if width > canvas_w * 0.5:  # very wide logo: size the canvas by width instead
        canvas_w = int(round(width / 0.5))
        canvas_h = int(round(canvas_w * 9 / 16.0))
    left = (canvas_w - width) // 2
    top = (canvas_h - height) // 2
    black = b'\x00' * (1 + 3 * canvas_w)
    comp = zlib.compressobj(9)
    parts = []
    for y in range(canvas_h):
        ly = y - top
        if 0 <= ly < height:
            line = bytearray(black)
            line[1 + 3 * left:1 + 3 * (left + width)] = rgb[ly]
            parts.append(comp.compress(bytes(line)))
        else:
            parts.append(comp.compress(black))
    parts.append(comp.flush())
    ihdr = struct.pack('>IIBBBBB', canvas_w, canvas_h, 8, 2, 0, 0, 0)
    return PNG_SIG + _chunk(b'IHDR', ihdr) + _chunk(b'IDAT', b''.join(parts)) + _chunk(b'IEND', b'')
