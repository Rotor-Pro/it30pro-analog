#!/usr/bin/env python3
"""Godox's own big digits, scaled down to the two sizes the patch needs.

The firmware has no digits between 22 and 42 px. This takes the 42 px font of the
stock power number (space . 0-9 F L O T) out of your stock image, scales every
glyph by 4/7 to a 24 px line or by 16/21 to a 32 px one, and packs the result as
an LVGL font. tools/build.py puts it into the erased flash behind the application.

The scaling is written out here in whole numbers (a Lanczos filter, the two-pass,
22-bit fixed-point method of the Pillow library's resize, whose result this is
byte for byte), so that docs/installer/patch.js can do exactly the same in a browser.
"""
import math, struct, sys

LOAD_BASE = 0x0800C000
SRC_FONT  = 0x0806B250         # the stock big digits in the Fuji image; tools/build.py sets the model's own
NUM, DEN  = 4, 7               # the scale: 42 px -> 24 px (use() changes it)
SIZES     = {24: (4, 7, 24, 2), 32: (16, 21, 32, 3)}     # line height: scale, line, baseline
GLYPH_SIZE = 8                 # bytes to a glyph's record; 16 where LVGL was built for large fonts (the iT32). tools/build.py sets it
GLYPHS    = 17                 # glyph ids 0..16: reserved, space, '.', 0-9, F L O T


def _u(d, a, fmt):
    return struct.unpack_from(fmt, d, a - LOAD_BASE)


def glyph_record(b):
    """(where its pixels start, advance in 1/16 px, width, height, offsets) from either kind of record."""
    if GLYPH_SIZE == 16:
        return struct.unpack_from('<IIHHhh', b)
    w0, w, h, ox, oy = struct.unpack_from('<IBBbb', b)
    return w0 & 0xFFFFF, w0 >> 20, w, h, ox, oy


def read_font(d):
    """The stock font: (lv_font_t bytes, dsc fields, cmap bytes, unicode list, glyph list)."""
    font = d[SRC_FONT - LOAD_BASE:SRC_FONT - LOAD_BASE + 28]
    line_h, base = struct.unpack_from('<hh', font, 8)
    dsc, = struct.unpack_from('<I', font, 16)
    bitmap, gdsc, cmaps, kern, kscale, bits, cache = _u(d, dsc, '<IIIIHHI')
    assert bits == 0x0801, 'not the plain 4 bpp, one-cmap font this expects'
    cmap = d[cmaps - LOAD_BASE:cmaps - LOAD_BASE + 20]
    ulist_at, = struct.unpack_from('<I', cmap, 8)
    n, = struct.unpack_from('<H', cmap, 16)
    ulist = d[ulist_at - LOAD_BASE:ulist_at - LOAD_BASE + 2 * n]
    glyphs = []
    for g in range(GLYPHS):
        idx, adv, bw, bh, ox, oy = glyph_record(d[gdsc - LOAD_BASE + GLYPH_SIZE * g:])
        raw = d[bitmap - LOAD_BASE + idx:bitmap - LOAD_BASE + idx + (bw * bh + 1) // 2]
        px = [(raw[i // 2] >> (4 if i % 2 == 0 else 0)) & 15 for i in range(bw * bh)]
        glyphs.append(dict(adv=adv, w=bw, h=bh, ox=ox, oy=oy, px=px))
    return font, line_h, base, cache, cmap, ulist, glyphs


# Each glyph is drawn into a cell whose sides divide by 7, so the scaled cell is
# whole pixels and every glyph keeps its place relative to the baseline.
CW, CH, X0, TOP = 49, 56, 7, 7


BITS = 22                      # the weights are whole numbers of 2**-22


def _lanczos(x):
    if not -3.0 <= x < 3.0:
        return 0.0
    if x == 0.0:
        return 1.0
    a, b = x * math.pi, x / 3 * math.pi
    return math.sin(a) / a * (math.sin(b) / b)


def _weights(size, out):
    """For each output pixel: (first input pixel, its whole-number weights)."""
    scale = size / out
    fscale = max(scale, 1.0)
    support = 3.0 * fscale
    rows = []
    for i in range(out):
        center = (i + 0.5) * scale
        lo = max(int(center - support + 0.5), 0)
        hi = min(int(center + support + 0.5), size)
        w = [_lanczos((x - center + 0.5) / fscale) for x in range(lo, hi)]
        total = sum(w)
        rows.append((lo, [int(v / total * (1 << BITS) + (0.5 if v >= 0 else -0.5)) for v in w]))
    return rows


def _resize(px, w, h, ow, oh):
    """Rows of 0..255, w x h -> ow x oh: first across, then down, each rounded to 0..255."""
    clip = lambda v: min(max(v >> BITS, 0), 255)
    half = 1 << (BITS - 1)
    cols, rows = _weights(w, ow), _weights(h, oh)
    wide = [[clip(half + sum(row[lo + i] * k for i, k in enumerate(ks))) for lo, ks in cols] for row in px]
    return [[clip(half + sum(wide[lo + i][x] * k for i, k in enumerate(ks))) for x in range(ow)] for lo, ks in rows]


def scale_glyph(g, line_h, base):
    adv = int(g['adv'] * NUM / DEN + 0.5)
    if g['w'] == 0:
        return dict(adv=adv, w=0, h=0, ox=0, oy=0, px=[])
    cell = [[0] * CW for _ in range(CH)]
    baseline = TOP + line_h - base
    gx, gy = X0 + g['ox'], baseline - g['oy'] - g['h']
    for y in range(g['h']):
        for x in range(g['w']):
            if 0 <= gx + x < CW and 0 <= gy + y < CH:
                cell[gy + y][gx + x] = g['px'][y * g['w'] + x] * 17
    ow, oh = CW * NUM // DEN, CH * NUM // DEN
    q = [[(v + 8) // 17 for v in row] for row in _resize(cell, CW, CH, ow, oh)]    # back to 16 levels
    ys = [y for y in range(oh) if any(q[y])]
    xs = [x for x in range(ow) if any(q[y][x] for y in range(oh))]
    left, top, right, bottom = xs[0], ys[0], xs[-1] + 1, ys[-1] + 1
    new_base = (TOP + line_h) * NUM // DEN - NEW_BASE  # the scaled baseline, as a cell row
    return dict(adv=adv, w=right - left, h=bottom - top, ox=left - X0 * NUM // DEN, oy=new_base - bottom,
                px=[q[y][x] for y in range(top, bottom) for x in range(left, right)])


NEW_LINE, NEW_BASE = 24, 2


def use(size):
    """Make the functions below work at this line height."""
    global NUM, DEN, NEW_LINE, NEW_BASE
    NUM, DEN, NEW_LINE, NEW_BASE = SIZES[size]


def scaled(d, size=24):
    use(size)
    font, line_h, base, cache, cmap, ulist, glyphs = read_font(d)
    assert (line_h, base) == (42, 4)
    return font, cache, cmap, ulist, [scale_glyph(g, line_h, base) for g in glyphs]


def build(d, at, size=24):
    """The font as bytes, to be placed at flash address `at`. lv_font_t comes first."""
    font, cache, cmap, ulist, glyphs = scaled(d, size)
    A_DSC, A_CMAP, A_ULIST, A_GDSC = 32, 56, 76, 76 + len(ulist)
    A_GDSC += (-A_GDSC) % 4
    A_BITMAP = A_GDSC + GLYPH_SIZE * (GLYPHS + 1)

    bitmap, gdsc = bytearray(), bytearray()
    for g in glyphs:
        idx = len(bitmap)
        px = g['px'] + [0] * (len(g['px']) % 2)
        bitmap += bytes((px[i] << 4) | px[i + 1] for i in range(0, len(px), 2))
        if GLYPH_SIZE == 16:
            gdsc += struct.pack('<IIHHhh', idx, g['adv'], g['w'], g['h'], g['ox'], g['oy'])
        else:
            gdsc += struct.pack('<IBBbb', idx | g['adv'] << 20, g['w'], g['h'], g['ox'], g['oy'])
    gdsc += bytes(GLYPH_SIZE)                                    # one spare entry, as the stock table has

    out = bytearray(A_BITMAP)
    out[0:28] = font                                    # same glyph routines as every stock font
    struct.pack_into('<hh', out, 8, NEW_LINE, NEW_BASE)
    struct.pack_into('<I', out, 16, at + A_DSC)
    # no kerning; the cache is the stock big font's own, which is safe to share
    # because letters and glyph ids are the same in both fonts
    struct.pack_into('<IIIIHHI', out, A_DSC, at + A_BITMAP, at + A_GDSC, at + A_CMAP, 0, 0, 0x0801, cache)
    out[A_CMAP:A_CMAP + 20] = cmap
    struct.pack_into('<I', out, A_CMAP + 8, at + A_ULIST)
    out[A_ULIST:A_ULIST + len(ulist)] = ulist
    out[A_GDSC:A_GDSC + len(gdsc)] = gdsc
    out += bitmap
    out += bytes((-len(out)) % 4)
    return bytes(out)
