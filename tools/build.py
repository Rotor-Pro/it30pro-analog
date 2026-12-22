#!/usr/bin/env python3
"""Build a patched firmware from your own copy of Godox's, or check one.

  python3 tools/build.py                        # every stock image in firmware/
  python3 tools/build.py iT30ProF_V1.02         # one of them
  python3 tools/build.py --verify out/x.bin     # rebuild it from source and compare
  options: --fnumber 8 --iso 400 (what the flash starts with), --no-mark

Nothing of Godox's is in this repository. The stock image has to be the exact
file models/<image>.h was made for (its MD5 is written there), or this refuses.

What changes in the image, and nothing else:
  - code and two fonts in the erased flash behind the application
  - six calls, one jump and one pointer, which lead there
  - "V" to "X" in the two version texts (so Device Info shows a patched flash)
  - the MD5 in the trailer, which the updater checks
"""
import argparse, hashlib, math, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import mkfont

VERSION     = 27
BASE        = 0x0800C000
FREE_END    = 0xA0000          # the hot-shoe MCU's image follows
# PAYLOAD_END, where the trailer follows, is in models/<image>.h
MAGIC       = bytes.fromhex('aa55669977882233')
RECORD      = b'iT3d'
MEASURE     = False            # --measure: Bounce says how many pictures a second the flash managed
# site: (the stub's entry, the stock routine that is called there)
CALLS = {'SITE_BAND': (0, 'STOCK_DRAWER'), 'SITE_UP': (8, 'STOCK_UP'), 'SITE_DOWN': (12, 'STOCK_DOWN'),
         'SITE_UNPACK': (16, 'STOCK_UNPACK'), 'SITE_PACK_TRIGGER': (20, 'STOCK_PACK'), 'SITE_PACK_SAVER': (20, 'STOCK_PACK')}
JUMPS = {'SITE_MENU': (24, 'STOCK_MENU')}      # the same for a plain jump


def header(model):
    path = os.path.join(HERE, 'models', model + '.h')
    if not os.path.exists(path):
        sys.exit('no models/%s.h: this firmware has not been mapped' % model)
    t = open(path).read()
    h = {k: int(v, 16) for k, v in re.findall(r'#define (\w+)\s+0x([0-9A-F]+)', t)}
    return h, re.search(r'MD5 ([0-9a-f]{32})', t).group(1)


def stock(model):
    path = os.path.join(HERE, 'firmware', model + '.bin')
    if not os.path.exists(path):
        sys.exit('put Godox\'s %s.bin into firmware/ first (firmware/README.md says where it is)' % model)
    d = open(path, 'rb').read()
    if hashlib.md5(d).hexdigest() != header(model)[1]:
        sys.exit('%s is not the stock file models/%s.h was made for' % (path, model))
    return d


def bl(site, target, link=1):
    off = target - (site + 4)
    assert not off & 1 and -(1 << 24) <= off < 1 << 24
    s, i1, i2 = (off >> 24) & 1, (off >> 23) & 1, (off >> 22) & 1
    return struct.pack('<HH', 0xF000 | s << 10 | (off >> 12) & 0x3FF,
                       (0xD000 if link else 0x9000) | (i1 ^ s ^ 1) << 13 | (i2 ^ s ^ 1) << 11 | (off >> 1) & 0x7FF)


def binutils(name):
    """An ARM ld.bfd / objcopy / size: any GNU toolchain for arm-none-eabi, or ARM_PREFIX=/path/to/arm-...-"""
    import shutil
    for prefix in (os.environ.get('ARM_PREFIX'), 'arm-none-eabi-', 'arm-linux-gnueabi-'):
        p = prefix and shutil.which(prefix + name)
        if p:
            return p
    sys.exit('no arm-none-eabi-%s found: install the GNU Arm toolchain or set ARM_PREFIX' % name)


def compile_stub(model, at, font24, font32, stop, iso_thirds, version):
    head = os.path.join(HERE, 'models', model + '.h')
    cc = [os.environ.get('CLANG', 'clang'), '--target=armv7em-none-eabi', '-mcpu=cortex-m4', '-mthumb', '-mfloat-abi=soft']
    with tempfile.TemporaryDirectory() as td:
        f = lambda n: os.path.join(td, n)
        subprocess.run(cc + ['-x', 'assembler-with-cpp', '-include', head, '-c', os.path.join(HERE, 'patch', 'entry.S'),
                             '-o', f('entry.o')], check=True)
        C = ['-Os', '-ffreestanding', '-fno-builtin', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
             '-ffunction-sections', '-Wall', '-Wextra', '-Werror']
        subprocess.run(cc + C + ['-include', head,
                             '-DDEFAULT_STOP=%d' % stop, '-DISO_THIRDS=%d' % iso_thirds, '-DVERSION=%d' % version,
                             '-DOWN_FONT=((const void*)0x%08X)' % font24, '-DOWN_FONT_32=((const void*)0x%08X)' % font32,
                             '-c', os.path.join(HERE, 'patch', 'ui.c'), '-o', f('ui.o')], check=True)
        subprocess.run(cc + C + ['-include', head] + (['-DBOUNCE_MEASURE'] if MEASURE else []) +
                            ['-c', os.path.join(HERE, 'patch', 'bounce.c'), '-o', f('bounce.o')], check=True)
        subprocess.run([binutils('ld.bfd'), '-T', os.path.join(HERE, 'patch', 'stub.ld'), '--defsym', 'STUB_AT=0x%X' % at,
                        '-o', f('stub.elf'), f('entry.o'), f('ui.o'), f('bounce.o')], check=True)
        sizes = subprocess.run([binutils('size'), '-A', f('stub.elf')], check=True, capture_output=True, text=True).stdout
        for l in sizes.splitlines():
            p = l.split()
            if len(p) > 1 and p[0] in ('.data', '.bss') and int(p[1]):
                sys.exit('the stub has %s: it must not need RAM set up for it' % p[0])
        subprocess.run([binutils('objcopy'), '-O', 'binary', '-j', '.text', f('stub.elf'), f('stub.bin')], check=True)
        text = open(f('stub.bin'), 'rb').read()
    if text[-8:-4] != RECORD or text[-1] != version:
        sys.exit('the stub does not end in its build record')
    return text


def patch(model, stop, iso_thirds, mark):
    """(patched image, [(what, first, last + 1)] of every byte that may differ)"""
    h, _ = header(model)
    d, end = stock(model), h['PAYLOAD_END']
    out, touched = bytearray(d), []

    def put(what, address, b):
        o = address - BASE
        out[o:o + len(b)] = b
        touched.append((what, o, o + len(b)))

    mkfont.SRC_FONT, mkfont.GLYPH_SIZE = h['FONT_42'], h['FONT_GLYPH']
    at24 = (h['IMAGE_END'] + 15) & ~15
    font = mkfont.build(d, at24, 24)
    at32 = (at24 + len(font) + 15) & ~15
    big = mkfont.build(d, at32, 32)
    at = (at32 + len(big) + 15) & ~15
    stub = compile_stub(model, at, at24, at32, stop, iso_thirds, VERSION)
    if at + len(stub) > BASE + FREE_END:
        sys.exit('the patch does not fit')
    if any(x != 0xFF for x in d[at24 - BASE:FREE_END]):
        sys.exit('the flash behind the application is not erased')
    put('24 px digits', at24, font)
    put('32 px digits', at32, big)
    put('the patch', at, stub)
    for site, (entry, routine) in CALLS.items():
        o = h[site] - BASE
        if d[o:o + 4] != bl(h[site], h[routine]):
            sys.exit('%s: no call of %s at 0x%08X' % (model, routine, h[site]))
        put('call at 0x%08X' % h[site], h[site], bl(h[site], at + entry))
    for site, (entry, routine) in JUMPS.items():
        o = h[site] - BASE
        if d[o:o + 4] != bl(h[site], h[routine], 0):
            sys.exit('%s: no jump to %s at 0x%08X' % (model, routine, h[site]))
        put('jump at 0x%08X' % h[site], h[site], bl(h[site], at + entry, 0))
    o = h['SITE_READ_PTR'] - BASE
    if struct.unpack_from('<I', d, o)[0] != h['STOCK_READ'] | 1:
        sys.exit('%s: no pointer to the input routine at 0x%08X' % (model, h['SITE_READ_PTR']))
    put('pointer at 0x%08X' % h['SITE_READ_PTR'], h['SITE_READ_PTR'], struct.pack('<I', (at + 4) | 1))
    if mark:
        texts = [m.start() for m in re.finditer(rb'V%d\.%d%d', d[:end])]
        if len(texts) != 2:
            sys.exit('%s: expected two version texts, found %d' % (model, len(texts)))
        for t in texts:
            put('version text', BASE + t, b'X')
    put('trailer MD5', BASE + end, hashlib.md5(out[:end]).digest())
    if not out.endswith(MAGIC) or len(out) != len(d):
        sys.exit('unexpected trailer')
    return bytes(out), touched, (at, len(stub))


def verify(model, image, stop, iso_thirds, mark):
    """What can be said about a finished image without trusting the code that made it."""
    d, end = stock(model), header(model)[0]['PAYLOAD_END']
    want, touched, _ = patch(model, stop, iso_thirds, mark)
    allowed = set()
    for _, a, b in touched:
        allowed.update(range(a, b))
    differ = [i for i in range(len(d)) if d[i] != image[i]]
    checks = [(len(image) == len(d), 'same size as the stock image'),
              (image == want, 'byte for byte what the source builds'),
              (all(i in allowed for i in differ), 'only the announced places differ (%d bytes)' % len(differ)),
              (image[FREE_END:end] == d[FREE_END:end], 'the hot-shoe MCU\'s firmware is untouched'),
              (hashlib.md5(image[:end]).digest() == image[end:end + 16], 'the trailer\'s MD5 is right'),
              (image[end + 16:] == d[end + 16:], 'the trailer\'s name and end mark are the stock ones')]
    for ok, text in checks:
        print('  %s %s' % ('ok ' if ok else '***', text))
    return all(ok for ok, _ in checks)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('models', nargs='*')
    p.add_argument('--fnumber', type=float, default=8)
    p.add_argument('--iso', type=float, default=400)
    p.add_argument('--no-mark', action='store_true')
    p.add_argument('--measure', action='store_true', help='a test build: the game shows how fast the screen was')
    p.add_argument('--verify', metavar='IMAGE')
    a = p.parse_args()
    global MEASURE
    MEASURE = a.measure
    if a.verify:
        image = open(a.verify, 'rb').read()
        at = image.rfind(RECORD, 0, FREE_END)
        if at < 0 or image[at + 7] != VERSION:
            sys.exit('no build record of version %d in %s' % (VERSION, a.verify))
        stop, thirds = struct.unpack_from('<Bb', image, at + 4)
        names = [m[:-2] for m in sorted(os.listdir(os.path.join(HERE, 'models'))) if m.endswith('.h')]
        model = [m for m in names if os.path.exists(os.path.join(HERE, 'firmware', m + '.bin')) and stock(m)[header(m)[0]['PAYLOAD_END'] + 16:] == image[header(m)[0]['PAYLOAD_END'] + 16:]]
        if len(model) != 1:
            sys.exit('cannot tell which firmware this is')
        print(model[0])
        sys.exit(0 if verify(model[0], image, stop, thirds, b'X%d.%d%d' in image) else 'NOT OK: do not flash this')
    stop, thirds = round(2 * math.log2(a.fnumber)), round(3 * math.log2(a.iso / 100))
    if not 1 <= stop <= 9 or not -6 <= thirds <= 18:
        sys.exit('f/1.4 to f/22 and ISO 25 to 6400, please')
    models = a.models or [m[:-2] for m in sorted(os.listdir(os.path.join(HERE, 'models')))
                          if m.endswith('.h') and os.path.exists(os.path.join(HERE, 'firmware', m[:-2] + '.bin'))]
    if not models:
        sys.exit('no stock image in firmware/ (firmware/README.md says where they are)')
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    for m in models:
        image, touched, (at, size) = patch(m, stop, thirds, not a.no_mark)
        out = os.path.join(HERE, 'out', '%s_analog_v%d%s.bin' % (m, VERSION, '-measure' if MEASURE else ''))
        open(out, 'wb').write(image)
        print('%s  patch at 0x%08X, %d bytes' % (os.path.relpath(out, HERE), at, size))
        if not verify(m, open(out, 'rb').read(), stop, thirds, not a.no_mark):
            os.remove(out)
            sys.exit('NOT OK, removed')


if __name__ == '__main__':
    main()
