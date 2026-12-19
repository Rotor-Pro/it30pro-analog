#!/usr/bin/env python3
"""Draw the patch's screens as the flash would: the real patch/ui.c, run on this
computer by test/host.c, drawn with the fonts in your stock image.

  python3 tools/render.py OUT.png [--scale 2] [--columns 2] < script

The script is test/host.c's command language, with one addition: `shot TITLE`
takes a picture. Godox's own top bar is not drawn (it is not the patch's).
"""
import argparse, os, re, struct, subprocess, sys, tempfile
from PIL import Image, ImageChops, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import mkfont

BASE = 0x0800C000
HIDDEN = 1


def header(model):
    t = open(os.path.join(HERE, 'models', model + '.h')).read()
    return {k: int(v, 16) for k, v in re.findall(r'#define (\w+)\s+0x([0-9A-F]+)', t)}


def stock_font(d, at):
    """An LVGL font as {character: (advance, w, h, ox, oy, pixels)}, with its line height and baseline."""
    u = lambda a, f: struct.unpack_from(f, d, a - BASE)
    line, base = u(at + 8, '<hh')
    dsc, = u(at + 16, '<I')
    bitmap, gdsc, cmaps, _, _, bits, _ = u(dsc, '<IIIIHHI')
    out = {}
    for ch in map(chr, range(32, 127)):
        g = 0
        for i in range(bits & 0x1FF):
            start, length, gid0, ulist, glist, count, kind = u(cmaps + 20 * i, '<IHHIIHB')
            rel = ord(ch) - start
            if 0 <= rel < length:
                if kind == 2:
                    g = gid0 + rel
                elif kind == 0:
                    g = gid0 + u(glist + rel, '<B')[0]
                else:
                    codes = u(ulist, '<%dH' % count)
                    if rel in codes:
                        k = codes.index(rel)
                        g = gid0 + (k if kind == 3 else u(glist + 2 * k, '<H')[0])
                break
        if g:
            w0, w1 = u(gdsc + 8 * g, '<II')
            w, h = w1 & 0xFF, (w1 >> 8) & 0xFF
            ox, oy = struct.unpack('bb', bytes([(w1 >> 16) & 0xFF, w1 >> 24]))
            raw = d[bitmap - BASE + (w0 & 0xFFFFF):]
            out[ch] = (w0 >> 20, w, h, ox, oy, [(raw[i // 2] >> (0 if i & 1 else 4)) & 15 for i in range(w * h)])
    return line, base, out


def own_font(d, size):
    _, _, cmap, ulist, glyphs = mkfont.scaled(d, size)
    start, = struct.unpack_from('<I', cmap, 0)
    codes = [start + c for c in struct.unpack('<%dH' % (len(ulist) // 2), ulist)]
    return mkfont.NEW_LINE, mkfont.NEW_BASE, {
        chr(c): (g['adv'], g['w'], g['h'], g['ox'], g['oy'], g['px']) for c, g in zip(codes, glyphs[1:])}


def rgb(c):
    r, g, b = c >> 11, (c >> 5) & 63, c & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def rounded(box, radius):
    """An antialiased mask of a rounded box on the whole screen."""
    m = Image.new('L', (320 * 4, 172 * 4), 0)
    x, y, w, h = [4 * v for v in box]
    if w > 0 and h > 0:
        ImageDraw.Draw(m).rounded_rectangle((x, y, x + w - 1, y + h - 1), min(4 * radius, w // 2, h // 2), fill=255)
    return m.resize((320, 172), Image.BOX)


class Screen:
    def __init__(self, fonts):
        self.fonts, self.im = fonts, Image.new('RGB', (320, 172), 0)

    def width(self, font, text):
        return sum((self.fonts[font][2][c][0] + 8) >> 4 for c in text if c in self.fonts[font][2])

    def draw(self, node, origin, size, clip):
        kind, flags, align, dx, dy, w, h, radius, corner, bg, bg_opa, bc, b_opa, bw, colour, font, text = node[0]
        if flags & HIDDEN:
            return
        if kind == 'label':
            w, h = self.width(font, text), self.fonts[font][0]
        px, py = origin
        pw, ph = size
        x = px + dx + {2: (pw - w) // 2, 9: (pw - w) // 2, 3: pw - w, 8: pw - w}.get(align, 0)
        y = py + dy + {7: (ph - h) // 2, 8: (ph - h) // 2, 9: (ph - h) // 2}.get(align, 0)
        if kind == 'label':
            line, base, glyphs = self.fonts[font]
            mask = Image.new('L', (320, 172), 0)
            for c in text:
                if c not in glyphs:
                    raise SystemExit('no %r in font %r: %r' % (c, font, text))
                adv, gw, gh, ox, oy, pxs = glyphs[c]
                if gw:
                    g = Image.new('L', (gw, gh))
                    g.putdata([p * 17 for p in pxs])
                    mask.paste(g, (x + ox, y + line - base - gh - oy), g)
                x += (adv + 8) >> 4
            self.im.paste(rgb(colour), (0, 0), ImageChops.multiply(mask, clip))
            return
        shape = rounded((x, y, w, h), radius)
        if bg_opa:
            self.im.paste(rgb(bg), (0, 0), ImageChops.multiply(shape, clip))
        if b_opa and bw:
            inner = rounded((x + bw, y + bw, w - 2 * bw, h - 2 * bw), max(0, radius - bw))
            self.im.paste(rgb(bc), (0, 0), ImageChops.multiply(ImageChops.subtract(shape, inner), clip))
        inside = ImageChops.multiply(clip, shape if corner else rounded((x, y, w, h), 0))
        for k in node[1]:
            self.draw(k, (x + bw, y + bw), (w - 2 * bw, h - 2 * bw), inside)


def tree(path):
    stack = []
    for l in open(path):
        f = l.rstrip('\n').split('\t')
        node = ((f[1], *map(int, f[2:17]), f[17]), [])
        del stack[int(f[0]):]
        if stack:
            stack[-1][1].append(node)
        stack.append(node)
        if len(stack) == 1:
            root = node
    return root


def shots(model, script, version=1):
    """[(title, 320 x 172 picture)] for a script, and what the harness printed."""
    h = header(model)
    d = open(os.path.join(HERE, 'firmware', model + '.bin'), 'rb').read()
    mkfont.SRC_FONT = h['FONT_42']
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, 'host')
        subprocess.run([os.environ.get('CC', 'clang'), '-g', '-Wall', '-DHOST_TEST', '-include', os.path.join(HERE, 'models', model + '.h'),
                        '-DDEFAULT_STOP=6', '-DISO_THIRDS=6', '-DVERSION=%d' % version, '-DOWN_FONT=((const void*)24)',
                        '-DOWN_FONT_32=((const void*)32)', '-I', os.path.join(HERE, 'test'), '-o', exe,
                        os.path.join(HERE, 'test', 'host.c'), os.path.join(HERE, 'patch', 'bounce.c')], check=True)
        lines, titles = [], []
        for l in script.splitlines():
            if l.startswith('shot '):
                lines.append('dump %s/%d' % (td, len(titles)))
                titles.append(l[5:])
            else:
                lines.append(l)
        said = subprocess.run([exe], input='\n'.join(lines) + '\n', capture_output=True, text=True, check=True).stdout
        # labels hold their font's address cut to 32 bits; ours are stood in for by 24 and 32
        fonts = {h['FONT_20']: stock_font(d, h['FONT_20']), h['FONT_17']: stock_font(d, h['FONT_17']),
                 24: own_font(d, 24), 32: own_font(d, 32)}
        out = []
        for i, t in enumerate(titles):
            s = Screen(fonts)
            for k in tree(os.path.join(td, str(i)))[1]:
                s.draw(k, (0, 0), (320, 172), Image.new('L', (320, 172), 255))
            out.append((t, s.im))
    return out, said


def sheet(pictures, scale, columns):
    from PIL import ImageFont
    pad, cap = 24, 30
    try:
        face = ImageFont.load_default(size=15)
    except TypeError:
        face = ImageFont.load_default()
    rows = (len(pictures) + columns - 1) // columns
    W, H = 320 * scale, 172 * scale
    im = Image.new('RGB', (columns * (W + pad) + pad, rows * (H + cap + pad) + pad), (30, 32, 36))
    glass = Image.new('L', (W * 2, H * 2), 0)
    ImageDraw.Draw(glass).rounded_rectangle((0, 0, 2 * W - 1, 2 * H - 1), 44 * scale, fill=255)
    glass = glass.resize((W, H), Image.LANCZOS)
    for i, (t, p) in enumerate(pictures):
        x, y = pad + (i % columns) * (W + pad), pad + (i // columns) * (H + cap + pad)
        im.paste(p.resize((W, H), Image.NEAREST), (x, y), glass)
        ImageDraw.Draw(im).text((x + 4, y + H + 8), t, fill=(190, 194, 200), font=face)
    return im


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('out')
    a.add_argument('--model', default='iT30ProF_V1.02')
    a.add_argument('--scale', type=int, default=2)
    a.add_argument('--columns', type=int, default=2)
    a = a.parse_args()
    pictures, said = shots(a.model, sys.stdin.read())
    sys.stdout.write(said)
    sheet(pictures, a.scale, a.columns).save(a.out)
