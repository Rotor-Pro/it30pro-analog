#!/usr/bin/env python3
"""Write models/<image>.h: where everything the patch touches sits in each firmware.

The Fuji image was mapped by hand (docs/FIRMWARE.md). For the others every
address is carried over by tools/port.py and then checked by what the bytes
there are: a call has to reach the routine it should, a pointer has to hold it.

  python3 tools/mkmodels.py            # needs the stock images in firmware/
"""
import hashlib, os, re, struct, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import port

REF = 'iT30ProF_V1.02'
IMAGES = [REF, 'iT30ProC_V1.02', 'iT30ProN_V1.02', 'iT30ProS_V1.07', 'iT30ProO_V1.01', 'iT30ProL_V1.01', 'iT32_V1.18', 'iT32R_V1.02']
DONE = {}                                                # name: (its image, its addresses)
BASE = port.BASE
# the iT32 is a relative, not a build of the same source: what votes cannot carry over was read by hand (docs/FIRMWARE.md)
FIXED = {'iT32_V1.18': {
    'STOCK_DRAWER': 0x0801546C, 'STOCK_UP': 0x0801D860, 'STOCK_DOWN': 0x0801493C, 'STOCK_READ': 0x0803B670,
    'STOCK_UNPACK': 0x080407BC, 'STOCK_PACK': 0x08014664, 'STOCK_TRIGGER': 0x0801FEBC, 'STOCK_LOADER': 0x080239B0,
    'STOCK_ERROR': 0x08016D64, 'A_BAND_HOLD': 0x20000B7E, 'A_GN_LOW': 0x20000B7F, 'A_PACKED': 0x200011F8}}
FIXED['iT32R_V1.02'] = {'STOCK_ERROR': 0x08016C1C}         # only test/boot.py uses it
# where the trailer lies, and 24 x log2 of the guide number: open, and with the wide panel (15 and 11; 15.4 and 9.1)
MORE = {'iT32_V1.18': {'PAYLOAD_END': 0xE1000, 'GN_OPEN': 95, 'GN_WIDE': 76, 'PIN_WHEEL_A': 0x27, 'PIN_WHEEL_B': 0x29, 'PIN_SET': 0x2C, 'PIN_MENU': 0x09, 'UNLOCK': 13, 'FONT_GLYPH': 16, 'BOOT_MARK': 0x551A0101, 'PIN_POWER': 0x08, 'PORT_A': 0x0040}}
MORE['iT32R_V1.02'] = dict(MORE['iT32_V1.18'], BOOT_MARK=0x551A0901, PIN_WHEEL_A=0x2F, PIN_WHEEL_B=0x70, PIN_SET=0x2E, PIN_MENU=0x21, PIN_POWER=0x2D, PORT_A=0x0010)           # the round head; its guide numbers are checked below like the rest
PARENT = {'iT32R_V1.02': 'iT32_V1.18'}                   # carried over from this one instead of the Fuji image
USUAL = {'PAYLOAD_END': 0xA8000, 'GN_OPEN': 94, 'GN_WIDE': 83, 'PIN_WHEEL_A': 0x70, 'PIN_WHEEL_B': 0x71, 'PIN_SET': 0x2E, 'PIN_MENU': 0x2C, 'UNLOCK': 11, 'FONT_GLYPH': 8, 'BOOT_MARK': 0xFFFFFFFF, 'PIN_POWER': 0x00, 'PORT_A': 0x0040}

# name: (address in the Fuji image, what it is)
CODE = {
    'LV_OBJ_CREATE':      (0x0803CE18, 'LVGL v8, under its own names'),
    'LV_LABEL_CREATE':    (0x0803AA70, ''),
    'LV_LABEL_SET_TEXT':  (0x0803B7E4, ''),
    'LV_LABEL_SET_TEXT_FMT': (0x0803B85A, ''),
    'LV_OBJ_ALIGN':       (0x0803C506, ''),
    'LV_OBJ_SET_SIZE':    (0x080406D8, ''),
    'LV_OBJ_ADD_FLAG':    (0x0803C3CE, ''),
    'LV_OBJ_CLEAR_FLAG':  (0x0803CCF6, ''),
    'LV_OBJ_ADD_EVENT_CB': (0x0803C330, ''),
    'LV_OBJ_GET_CHILD':   (0x0803D7F8, ''),
    'LV_OBJ_SET_LOCAL_STYLE_PROP': (0x080404F8, ''),
    'LV_OBJ_INVALIDATE_AREA': (0x0803F008, ''),
    'LV_INDEV_GET_ACT':   (0x0803A13C, ''),
    'LV_INDEV_GET_GESTURE_DIR': (0x0803A148, ''),
    'LV_EVENT_GET_CODE':  (0x08038504, ''),
    'LV_EVENT_GET_TARGET': (0x0803857C, ''),
    'STOCK_DRAWER':       (0x0800E9E0, 'draws the distance band'),
    'STOCK_READ':         (0x0802C7AC, "LVGL's encoder input: SET"),
    'STOCK_UP':           (0x0801534C, 'the wheel, one direction'),
    'STOCK_DOWN':         (0x0800E1D4, 'the wheel, the other'),
    'STOCK_MENU':         (0x080178AC, 'what the MENU key does'),
    'STOCK_UNPACK':       (0x08031540, 'settings record -> variables'),
    'STOCK_PACK':         (0x0800DF14, 'variables -> settings record'),
    'STOCK_SAVE_SOON':    (0x0801D90C, '"a setting changed"'),
    'STOCK_SAVER':        (0x0801D91C, 'writes a record to flash'),
    'STOCK_TRIGGER':      (0x08016FDC, 'decides when'),
    'STOCK_LOADER':       (0x08019504, 'reads the newest record at start-up (only test/emulate.py uses it)'),
    'STOCK_SCATTER':      (0x0800C190, 'sets up RAM at start-up (the same)'),
    'STOCK_DELAY_MS':     (0x08027E10, 'for test/boot.py: the two busy waits ...'),
    'STOCK_DELAY_US':     (0x08027E84, ''),
    'STOCK_ERROR':        (0x0800FE88, 'the error box'),
    'STOCK_REFRESH':      (0x08047D4C, "... and LVGL's refresh timer"),
}
FLASH = {
    'FONT_20':   (0x08055090, 'text, 20 px'),
    'FONT_17':   (0x08052FE0, 'text, 17 px'),
    'FONT_42':   (0x0806B250, 'the big digits tools/mkfont.py scales down'),
}
RAM = {
    'A_CAMERA':      (0x2000051E, '1 = a camera is talking on the shoe'),
    'A_FLASH_MODE':  (0x20000532, 'bits 0-1: 0 TTL, 1 M, 2 Multi'),
    'A_POWER':       (0x2000053E, 'tenths of a stop under full'),
    'A_BAND_HOLD':   (0x200005B2, '1 = the band is kept off'),
    'A_GN_LOW':      (0x200005B3, '1 = the wide panel is out: the lower guide number'),
    'A_SCREEN_NO':   (0x2000060F, '0 = the main screen without wireless'),
    'A_FEET':        (0x20000ED5, ''),
    'A_SET_KEY':     (0x20000A00, 'SET as last read'),
    'A_DIAL_GROUP':  (0x20000A14, "LVGL's focus group"),
    'A_TICK':        (0x20000AC0, "LVGL's clock, ms"),
    'A_LOCKED':      (0x200005BA, "1 = Godox's lock is on (the panel's lock tile); a held SET unlocks"),
    'A_LOCKS':       (0x2000007A, 'bit 1: the wheel is ignored, just after "turn the dial to unlock"'),
    'A_MAIN_SCREEN': (0x20000648, 'widget handles from here on'),
    'A_VALUE_BOX':   (0x20001298, ''),
    'A_PW_SLIDER':   (0x200012AC, ''),
    'A_BTN_PLUS':    (0x200012D4, ''),
    'A_BTN_MINUS':   (0x200012DC, ''),
    'A_PULL_DOWN':   (0x200011DC, ''),
    'A_PACKED':      (0x20000BB4, "the packer's buffer"),
    'A_ERROR':       (0x2000059F, 'bits 0-3: the error number (test/boot.py)'),
    'A_FINGER':      (0x20000A08, "LVGL's pointer device (test/boot.py)"),
    'A_REFRESHED':   (0x20000A44, "LVGL's refresh state; the display is at +4 (test/boot.py)"),
}


def bl_target(d, off):
    h, l = struct.unpack_from('<HH', d, off)
    if h & 0xF800 != 0xF000 or l & 0xD000 != 0xD000:
        return None
    s = (h >> 10) & 1
    i1, i2 = (~((l >> 13) ^ s)) & 1, (~((l >> 11) ^ s)) & 1
    v = (s << 24) | (i1 << 23) | (i2 << 22) | ((h & 0x3FF) << 12) | ((l & 0x7FF) << 1)
    return BASE + off + 4 + (v - (1 << 25) if s else v)


def jumps(d, target):
    """Every B.W to target."""
    out = []
    for off in range(0, 0x90000, 2):
        h, l = struct.unpack_from('<HH', d, off)
        if h & 0xF800 == 0xF000 and l & 0xD000 == 0x9000 and bl_target(d[off:off + 2] + struct.pack('<H', l | 0x4000), 0) == target - off:
            out.append(BASE + off)
    return out


def calls(img, target, lo=0, hi=1 << 32):
    """Every BL in the instruction stream to target, between two addresses."""
    return [a for a, text, refs, size in img.ins
            if lo <= a < hi and ('call', target) in refs and bl_target(img.d, a - BASE) == target]


def one(what, l):
    if len(l) != 1:
        raise SystemExit('%s: expected exactly one, found %s' % (what, [hex(x) for x in l]))
    return l[0]


def regions(d):
    """The start-up code's region table: [(source, destination, size)]. The last two only clear RAM."""
    for off in range(0x80000, 0x9FFF0, 4):
        r = [struct.unpack_from('<4I', d, off + 16 * k) for k in range(3)]
        if r[0][1] == 0x20000000 and r[2][1] == 0x10000000 and r[2][2] == 0x10000 and r[1][1] == 0x20000000 + r[0][2]:
            return [x[:3] for x in r]
    raise SystemExit('no region table')


def model(name, ref, log):
    path = os.path.join(HERE, 'firmware', name + '.bin')
    img = ref if name == REF else port.Image(path)
    parent = None
    if name in PARENT:
        ref, parent = DONE[PARENT[name]]
    p = None if name == REF else port.Port(ref, img)
    d, out = img.d, {}
    for table in (CODE, FLASH, RAM):
        for n, (a, _) in table.items():
            a = parent[n] if parent else a
            if p is None:
                out[n] = a
                continue
            if n in FIXED.get(name, {}):
                out[n] = FIXED[name][n]
                continue
            c = p.find(a).most_common(2)
            if not c and table is CODE:
                raise SystemExit('%s: %s not found' % (name, n))
            if len(c) > 1 and c[0][1] < 4 * c[1][1]:
                raise SystemExit('%s: %s is ambiguous: %s' % (name, n, c))
            out[n] = c[0][0]
            log.append((name, n, a, c[0][0], c[0][1]))
    # the places the patch bends, found by what they reach, not by votes
    s = {}
    s['SITE_BAND'] = one(name + ' band call', calls(img, out['STOCK_DRAWER']))
    s['SITE_UP'] = one(name + ' wheel up', calls(img, out['STOCK_UP']))
    s['SITE_DOWN'] = one(name + ' wheel down', calls(img, out['STOCK_DOWN']))
    s['SITE_MENU'] = one(name + ' jump to MENU', jumps(d, out['STOCK_MENU']))
    s['SITE_UNPACK'] = one(name + ' unpack call', calls(img, out['STOCK_UNPACK']))
    s['SITE_PACK_SAVER'] = one(name + ' pack in saver', calls(img, out['STOCK_PACK'], out['STOCK_SAVER'], out['STOCK_SAVER'] + 0x20))
    s['SITE_PACK_TRIGGER'] = calls(img, out['STOCK_PACK'], out['STOCK_TRIGGER'], out['STOCK_TRIGGER'] + 0xB0)[0]
    ptr = struct.pack('<I', out['STOCK_READ'] | 1)
    s['SITE_READ_PTR'] = one(name + ' read pointer', [BASE + o for o in range(0, 0x90000, 4) if d[o:o + 4] == ptr])
    # the record's spare bits: bytes 41-45 are five variables in a row that the loader masks with 1
    i = img.index[s['SITE_UNPACK']]
    masks = [k for k in range(i, i + 160) if re.match(r'and(\.w)? \w+, \w+, #1$', img.ins[k][1])]
    one(name + ' mask in the loader', masks)
    reg = regions(d)
    s['IMAGE_END'] = reg[1][0]
    sp = img.word(BASE)
    if reg[1][1] + reg[1][2] != sp:
        raise SystemExit(name + ': RAM does not end at the stack')
    own = 0x2001FC00
    above = sorted({v for _, _, refs, _ in img.ins for k, v in refs if k in ('lit', 'mem', 'sum') and sp < v < 0x20020000})
    if above != [0x2001FFF0]:
        raise SystemExit('%s: RAM above the stack is referred to: %s' % (name, [hex(x) for x in above]))
    s['OWN_RAM'] = own
    if any(x != 0xFF for x in d[reg[1][0] - BASE:0xA0000]):
        raise SystemExit(name + ': the flash behind the application is not erased')
    more = MORE.get(name, USUAL)
    end = more['PAYLOAD_END']
    if hashlib.md5(d[:end]).digest() != d[end:end + 16]:
        raise SystemExit(name + ': the image fails its own MD5')
    with open(os.path.join(HERE, 'models', name + '.h'), 'w') as f:
        f.write('/* %s: where the patch finds things. Made by tools/mkmodels.py; do not edit. */\n' % name)
        f.write('/* stock image: MD5 %s */\n' % hashlib.md5(d).hexdigest())
        for title, table in (('routines', CODE), ('fonts', FLASH), ('variables and widget handles', RAM)):
            f.write('\n/* %s */\n' % title)
            for n, (_, note) in table.items():
                f.write('#define %-28s 0x%08X%s\n' % (n, out[n], '  /* %s */' % note if note else ''))
        f.write('\n/* what the patch bends or owns */\n')
        for n, v in s.items():
            f.write('#define %-28s 0x%08X\n' % (n, v))
        f.write('\n/* what is not the same on all: the file, the guide number (24 x log2), the pins (port and bit), the unlock\n   screen, the bytes to a glyph in LVGL\'s fonts, the model mark in front of the application (the iT32s restart on a wrong one) */\n')
        for n, v in more.items():
            f.write('#define %-28s 0x%08X\n' % (n, v))
    DONE[name] = img, out
    print('%-15s %d instructions%s, application ends at 0x%08X, stack top 0x%08X'
          % (name, len(img.ins), '' if p is None else ', %.1f%% lined up with %s' % (100 * len(p.pair) / len(ref.ins), PARENT.get(name, 'the Fuji image')),
             s['IMAGE_END'], sp))


if __name__ == '__main__':
    ref, log = port.Image(os.path.join(HERE, 'firmware', REF + '.bin')), []
    for n in IMAGES:
        model(n, ref, log)
    weak = [x for x in log if x[4] < 4]
    print('%d addresses carried over; with fewer than 4 votes: %s' % (len(log), ', '.join('%s %s (%d)' % (a, b, v) for a, b, _, _, v in weak) or 'none'))
