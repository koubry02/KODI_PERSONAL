# -*- coding: utf-8 -*-
# KODI_PERSONAL build: a QR code as a picture, without another add-on (ISO/IEC
# 18004: bytes, level M, versions 1 to 10). Checked against the qrcode library
# in _tools/stub/tests/phone.py.
import struct
import zlib

# version: (error bytes per block, [(blocks, data bytes in each)])
BLOCKS = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
          6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
          10: (26, [(4, 43), (1, 44)])}
CROSSES = {1: (), 2: (6, 18), 3: (6, 22), 4: (6, 26), 5: (6, 30), 6: (6, 34), 7: (6, 22, 38), 8: (6, 24, 42),
           9: (6, 26, 46), 10: (6, 28, 50)}
MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3,
         lambda r, c: (r // 2 + c // 3) % 2, lambda r, c: r * c % 2 + r * c % 3,
         lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)

_EXP, _LOG = [1] * 512, [0] * 256
for _i in range(1, 512):
    _v = _EXP[_i - 1] * 2
    _EXP[_i] = _v ^ 0x11d if _v > 255 else _v
for _i in range(255):
    _LOG[_EXP[_i]] = _i


def _error_bytes(data, count):
    poly = [1]
    for i in range(count):
        poly = [a ^ (_EXP[_LOG[b] + i] if b else 0) for a, b in zip(poly + [0], [0] + poly)]
    rest = list(data) + [0] * count
    for i in range(len(data)):
        if rest[i]:
            for j, p in enumerate(poly):
                rest[i + j] ^= _EXP[_LOG[rest[i]] + _LOG[p]] if j and p else 0
    return rest[len(data):]


def _codewords(text):
    data = text.encode('utf-8')
    for version, (errors, groups) in sorted(BLOCKS.items()):
        room = sum(n * size for n, size in groups)
        wide = 16 if version > 9 else 8
        if (4 + wide + 7) // 8 + len(data) <= room:
            break
    else:
        raise ValueError('too long for a QR code')
    bits = '0100' + format(len(data), '0{}b'.format(wide)) + ''.join(format(b, '08b') for b in data)
    bits += '0' * min(4, room * 8 - len(bits))
    bits += '0' * (-len(bits) % 8)
    out = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    out += ([0xEC, 0x11] * room)[:room - len(out)]
    blocks, at = [], 0
    for n, size in groups:
        for _ in range(n):
            blocks.append(out[at:at + size])
            at += size
    checks = [_error_bytes(b, errors) for b in blocks]
    line = [b[i] for i in range(max(map(len, blocks))) for b in blocks if i < len(b)]
    return version, line + [c[i] for i in range(errors) for c in checks]


def _bch(value, poly, shift):
    rest = value << shift
    while rest.bit_length() >= poly.bit_length():
        rest ^= poly << (rest.bit_length() - poly.bit_length())
    return value << shift | rest


def _penalty(grid):
    size, score = len(grid), 0
    for lines in (grid, [list(c) for c in zip(*grid)]):
        for line in lines:
            text = ''.join('1' if x else '0' for x in line)
            run = 1
            for a, b in zip(text, text[1:] + 'x'):
                if a == b:
                    run += 1
                else:
                    score += run - 2 if run >= 5 else 0
                    run = 1
            for i in range(size - 10):
                score += 40 * (text[i:i + 11] in ('10111010000', '00001011101'))
    for r in range(size - 1):
        for c in range(size - 1):
            score += 3 * (grid[r][c] == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1])
    dark = sum(map(sum, grid)) * 100 // (size * size)
    return score + 10 * (abs(dark - 50) // 5)


def matrix(text):
    """Rows of True (dark) and False."""
    version, words = _codewords(text)
    size = 17 + 4 * version
    base = [[None] * size for _ in range(size)]

    def square(r, c, half, rings):
        for y in range(-half, half + 1):
            for x in range(-half, half + 1):
                if 0 <= r + y < size and 0 <= c + x < size:
                    base[r + y][c + x] = max(abs(y), abs(x)) in rings
    for r, c in ((3, 3), (3, size - 4), (size - 4, 3)):
        square(r, c, 4, (0, 1, 3))
    for r in CROSSES[version]:
        for c in CROSSES[version]:
            if base[r][c] is None or (r == 6) != (c == 6):
                if not (r < 9 and c < 9) and not (r < 9 and c > size - 10) and not (r > size - 10 and c < 9):
                    square(r, c, 2, (0, 2))
    for i in range(8, size - 8):
        base[6][i] = base[i][6] = i % 2 == 0
    base[size - 8][8] = True
    spots = [(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)]
    twins = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
    for r, c in spots + twins:
        base[r][c] = False if base[r][c] is None else base[r][c]
    if version > 6:
        number = _bch(version, 0x1f25, 12)
        for i in range(18):
            bit = bool(number >> i & 1)
            base[i // 3][size - 11 + i % 3] = base[size - 11 + i % 3][i // 3] = bit
    bits = ''.join(format(w, '08b') for w in words)
    path, up, col = [], True, size - 1
    while col > 0:
        col -= col == 6
        for r in (range(size - 1, -1, -1) if up else range(size)):
            path += [(r, c) for c in (col, col - 1) if base[r][c] is None]
        up, col = not up, col - 2
    best = None
    for number, mask in enumerate(MASKS):
        grid = [list(row) for row in base]
        for i, (r, c) in enumerate(path):
            grid[r][c] = (i < len(bits) and bits[i] == '1') != (mask(r, c) == 0)
        form = _bch(number, 0x537, 10) ^ 0x5412          # level M is 00
        for i, (a, b) in enumerate(zip(spots, twins)):
            grid[a[0]][a[1]] = grid[b[0]][b[1]] = bool(form >> (14 - i) & 1)
        grid[size - 8][8] = True
        score = _penalty(grid)
        if best is None or score < best[0]:
            best = score, grid
    return best[1]


def png(text, width, height, corner=36, share=84):
    """A white card with round corners and the code in its middle, WIDTH x HEIGHT,
    the rest see-through (grey with alpha)."""
    grid = matrix(text)
    step = (width * share // 100) // len(grid)
    side = step * len(grid)
    card = side + 8 * step
    left, top = (width - side) // 2, (height - side) // 2
    x0, y0 = (width - card) // 2, (height - card) // 2
    rows = []
    for y in range(height):
        row = bytearray(width * 2)
        for x in range(max(0, x0), min(width, x0 + card)) if y0 <= y < y0 + card else ():
            dx = max(x0 + corner - x, x - (x0 + card - 1 - corner), 0)
            dy = max(y0 + corner - y, y - (y0 + card - 1 - corner), 0)
            shade = min(255, max(0, int((corner + 0.5 - (dx * dx + dy * dy) ** 0.5) * 255)))
            r, c = (y - top) // step, (x - left) // step
            dark = 0 <= r < len(grid) and 0 <= c < len(grid) and grid[r][c]
            row[2 * x], row[2 * x + 1] = 0 if dark else 255, shade
        rows.append(b'\0' + bytes(row))

    def part(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    return (b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 4, 0, 0, 0))
            + part(b'IDAT', zlib.compress(b''.join(rows), 6)) + part(b'IEND', b''))
