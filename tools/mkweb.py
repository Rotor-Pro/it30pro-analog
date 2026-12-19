#!/usr/bin/env python3
"""Make docs/installer/patches.js: what the installer page adds to each stock image.

  python3 tools/mkweb.py            # write it (needs the stock images in firmware/ and the build tools)
  python3 tools/mkweb.py --check    # say whether the file in the repository is what the source builds

The page cannot compile, so it gets the compiled patch: for every model our own code, the calls, the jump
and the pointer that lead to it, and the "X" of the version text. Nothing of Godox's is in it. The two digit fonts are
made from Godox's own digits, so the page makes them itself from the reader's file (docs/installer/patch.js
does what tools/mkfont.py does, with the filter weights written here as whole numbers so that no browser can
round them differently), and then compares the whole result with the MD5 written here, which is the MD5 of
the image tools/build.py builds.
"""
import base64, hashlib, json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import build, mkfont

OUT = os.path.join(HERE, 'docs', 'installer', 'patches.js')
SYSTEMS = {'C': 'Canon', 'N': 'Nikon', 'S': 'Sony', 'F': 'Fujifilm', 'O': 'Olympus / Panasonic', 'L': 'Leica',
           'iT32': 'with any X5 foot', 'iT32R': 'round head, untested'}
ZIPS = {'L': 'Godox_iT30proL_%s.zip', 'iT32': 'Godox_iT32_%s.zip', 'iT32R': 'Godox_Firmware_iT32R_%s.zip'}   # the others: Godox_Firmware_iT30Pro?_V?.??.zip
STOP, ISO_THIRDS = 6, 6                        # f/8 and ISO 400, what tools/build.py builds without options


def make():
    models = {}
    for name in sorted(m[:-2] for m in os.listdir(os.path.join(HERE, 'models')) if m.endswith('.h')):
        h, stock_md5 = build.header(name)
        image, touched, _ = build.patch(name, STOP, ISO_THIRDS, True)
        flash, version = name.split('_')
        letter = flash[7:] if flash.startswith('iT30Pro') else flash
        fonts = [a for what, a, b in touched if what.endswith('digits')]
        models[letter] = {
            'name': name, 'system': SYSTEMS[letter], 'version': version,
            'zip': ZIPS.get(letter, 'Godox_Firmware_iT30Pro' + letter + '_%s.zip') % version,
            'size': len(image), 'payload': h['PAYLOAD_END'], 'glyph': h['FONT_GLYPH'], 'stock': stock_md5, 'patched': hashlib.md5(image).hexdigest(),
            'font42': h['FONT_42'], 'at24': build.BASE + fonts[0], 'at32': build.BASE + fonts[1],
            'writes': [[a, base64.b64encode(image[a:b]).decode()] for what, a, b in touched
                       if not what.endswith('digits') and what != 'trailer MD5'],
        }
    order = {k: models[k] for k in [*'CNSFOL', 'iT32', 'iT32R'] if k in models}
    weights = {}
    for num, den, _, _ in mkfont.SIZES.values():
        for size in (mkfont.CW, mkfont.CH):
            weights['%d>%d' % (size, size * num // den)] = mkfont._weights(size, size * num // den)
    return ('// Made by tools/mkweb.py from patch/ and models/. Do not edit: run the tool.\n'
            '// version: what tools/build.py calls VERSION. writes: [offset in the file, bytes in base64].\n'
            '// FONT_WEIGHTS: the filter of tools/mkfont.py, per "from>to" size: [first input pixel, weights in 2**-22].\n'
            'const PATCH_VERSION = %d;\nconst PATCHES = %s;\nconst FONT_WEIGHTS = %s;\n'
            % (build.VERSION, json.dumps(order, indent=1), json.dumps(weights, separators=(',', ':'))))


def main():
    text = make()
    if '--check' in sys.argv:
        same = os.path.exists(OUT) and open(OUT).read() == text
        print('docs/installer/patches.js is what the source builds' if same else 'docs/installer/patches.js is NOT what the source builds')
        sys.exit(0 if same else 1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w').write(text)
    print('%s: %d models, %d bytes' % (os.path.relpath(OUT, HERE), text.count('"name"'), len(text)))


if __name__ == '__main__':
    main()
