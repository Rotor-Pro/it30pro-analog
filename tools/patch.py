#!/usr/bin/env python3
"""Make the patched firmware from Godox's file, without a compiler.

  python3 tools/patch.py Godox_Firmware_iT30ProF_V1.02.zip     # or the .bin inside it
  python3 tools/patch.py FILE -o my.bin

This is the installer page in a terminal: it takes the compiled patch the page carries
(docs/installer/patches.js), makes the two digit fonts from Godox's own digits (tools/mkfont.py), and writes
the file only if its MD5 is that of the tested build. tools/build.py compiles the same thing from source.
Needs nothing but Python 3. tools/flash.py writes the result to the flash.
"""
import argparse, base64, hashlib, io, json, os, sys, zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import mkfont

PAYLOAD_END = 0xA8000          # the trailer follows, and starts with the MD5 of everything before it
md5 = lambda b: hashlib.md5(b).hexdigest()


def patches():
    t = open(os.path.join(HERE, 'docs', 'installer', 'patches.js')).read()
    at = lambda name: json.JSONDecoder().raw_decode(t, t.index('const %s = ' % name) + len('const %s = ' % name))[0]
    return at('PATCH_VERSION'), at('PATCHES')


def read(path):
    """The firmware in a .bin or in Godox's .zip."""
    d = open(path, 'rb').read()
    if d[:2] == b'PK':
        z = zipfile.ZipFile(io.BytesIO(d))
        names = [n for n in z.namelist() if n.lower().endswith('.bin')]
        if len(names) != 1:
            sys.exit('expected one .bin in %s, found %d' % (path, len(names)))
        d = z.read(names[0])
    return d


def apply(d, m):
    out = bytearray(d)
    mkfont.SRC_FONT = m['font42']
    for at, size in ((m['at24'], 24), (m['at32'], 32)):
        font = mkfont.build(d, at, size)
        out[at - mkfont.LOAD_BASE:at - mkfont.LOAD_BASE + len(font)] = font
    for at, b64 in m['writes']:
        b = base64.b64decode(b64)
        out[at:at + len(b)] = b
    out[PAYLOAD_END:PAYLOAD_END + 16] = hashlib.md5(out[:PAYLOAD_END]).digest()
    return bytes(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('file')
    p.add_argument('-o', metavar='OUT')
    a = p.parse_args()
    version, models = patches()
    d = read(a.file)
    if any(m['patched'] == md5(d) for m in models.values()):
        sys.exit('this file already has the patch in it')
    found = [m for m in models.values() if m['stock'] == md5(d)]
    if not found:
        sys.exit('this is not a firmware of Godox\'s that the patch was made for (MD5 %s);\nfirmware/README.md lists the six' % md5(d))
    m = found[0]
    out = apply(d, m)
    if md5(out) != m['patched']:
        sys.exit('the result is not the tested build; nothing was written')
    path = a.o or '%s_analog_v%d.bin' % (m['name'], version)
    open(path, 'wb').write(out)
    print('%s: the tested build for the %s (%s), MD5 %s' % (path, m['name'].split('_')[0], m['system'], m['patched']))


if __name__ == '__main__':
    main()
