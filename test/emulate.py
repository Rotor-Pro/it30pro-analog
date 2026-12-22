#!/usr/bin/env python3
"""Run Godox's own settings code in an ARM emulator, stock against patched.

  pip install unicorn;  python3 test/emulate.py [model ...]

For every model: set RAM up with the firmware's own start-up code, load a settings
record with its own loader, change a setting, save with its own saver. Then compare
all of RAM and the settings page of the two firmwares, byte for byte.
"""
import os, random, struct, sys
from unicorn import *
from unicorn.arm_const import *

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import build

PAGE, SLOTS, RECORD = 0x0800B800, 25, 80
SPARE, KEPT = 41, 5
RAM_END = 0x20020000
STOP = 0x08000100


def after_scatter(image):
    """Where the start-up code goes on once RAM is set up: the second call at its entry."""
    h, l = struct.unpack_from('<HH', image, 0x18C)
    assert h & 0xF800 == 0xF000 and l & 0xD000 == 0xD000 and not h & 0x400, 'no call at 0x18C'
    return build.BASE + 0x190 + ((h & 0x3FF) << 12 | (l & 0x7FF) << 1)


class Flash:
    """The main MCU with one image in it. Peripherals read as 0: nothing is ever busy."""

    def __init__(self, image, h, page=None):
        self.h = h
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.mem_map(0x08000000, 0x100000)
        u.mem_map(0x20000000, 0x20000)
        u.mem_map(0x10000000, 0x10000)
        u.mem_map(0x40000000, 0x10000000)
        u.mem_map(0xE0000000, 0x100000)
        u.mem_write(0x08000000, b'\xff' * 0xC000)
        u.mem_write(0x08008000, struct.pack('<I', h['BOOT_MARK']))     # the model's mark, not in the update file
        u.mem_write(build.BASE, image[:h['PAYLOAD_END']])
        u.mem_write(0x20000000, b'\xa5' * 0x20000)      # RAM comes up with anything in it
        if page:
            u.mem_write(PAGE, page)
        # the start-up code copies and clears RAM, then goes on to the C library's entry
        self.sp = struct.unpack('<I', image[:4])[0]
        u.reg_write(UC_ARM_REG_SP, RAM_END - 0x100)
        self.entry = after_scatter(image)
        u.emu_start(h['STOCK_SCATTER'] | 1, self.entry, count=5_000_000)
        if u.reg_read(UC_ARM_REG_PC) != self.entry:
            raise SystemExit('start-up code did not finish')

    def call(self, address, *args):
        u = self.u
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_SP, self.sp)
        u.reg_write(UC_ARM_REG_LR, STOP | 1)
        u.emu_start(address | 1, STOP, count=2_000_000)
        if u.reg_read(UC_ARM_REG_PC) != STOP:
            raise SystemExit('0x%08X did not return, stuck at 0x%08X' % (address, u.reg_read(UC_ARM_REG_PC)))
        return u.reg_read(UC_ARM_REG_R0)

    def ram(self):
        """Everything the firmware knows as RAM but its stack, in which dead return addresses lie."""
        return bytes(self.u.mem_read(0x20000000, self.sp - 0x400 - 0x20000000)) + bytes(self.u.mem_read(0x10000000, 0x10000))

    def page(self):
        return bytes(self.u.mem_read(PAGE, 2048))

    def poke(self, a, *b):
        self.u.mem_write(a, bytes(b))

    def peek(self, a, n=1):
        b = bytes(self.u.mem_read(a, n))
        return b[0] if n == 1 else b

    def save(self):
        """What the main loop does until the countdown of "a setting changed" is over."""
        self.call(self.h['STOCK_SAVE_SOON'])
        for _ in range(260):                             # iT30 Pro: under 60; iT32: 100, or 250 with a camera
            self.call(self.h['STOCK_TRIGGER'])


def newest(page):
    used = [i for i in range(SLOTS) if page[i * RECORD] == 0x5A]
    return (max(used), page[max(used) * RECORD:][:RECORD]) if used else (None, None)


def without(record):
    b = bytearray(record)
    for i in range(SPARE, SPARE + KEPT):
        b[i] &= 1
    return bytes(b)


def same(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None) is None


def check(model):
    h, _ = build.header(model)
    stock = build.stock(model)
    patched, _, _ = build.patch(model, 6, 6, True)
    say = []

    def ok(what, good):
        say.append(good)
        print('  %s %s' % ('ok ' if good else '***', what))

    # a record as this firmware writes it: defaults, then a few settings changed
    f = Flash(stock, h)
    f.call(h['STOCK_LOADER'])                             # an empty page: the firmware makes its first record
    f.poke(h['A_POWER'], 30)
    f.save()
    slot, record = newest(f.page())
    ok('the stock firmware makes and saves a record here (slot %s)' % slot, record is not None and record[SPARE:SPARE + KEPT] == bytes(x & 1 for x in record[SPARE:SPARE + KEPT]))
    page = f.page()

    s, p = Flash(stock, h, page), Flash(patched, h, page)
    s.call(h['STOCK_LOADER']); p.call(h['STOCK_LOADER'])
    ok('start-up: all of the firmware\'s RAM is the same after loading', same(s.ram(), p.ram()))

    s.save(); p.save()
    ok('nothing changed: neither saves', s.page() == page and p.page() == page)

    for x in (s, p):
        x.poke(h['A_POWER'], 50)
        x.save()
    ok('a stock setting changed: the same record in the same slot', s.page() == p.page() != page)
    ok('and the firmware\'s RAM is still the same', same(s.ram(), p.ram()))

    own = h['OWN_RAM']
    mine = [0x75, 0x2A, 0x13, 0x4B, 0x01]
    p.poke(own + 4, *mine)
    p.save()
    n, r = newest(p.page())
    ok('our settings changed: one more record', n == newest(s.page())[0] + 1)
    ok('which is the stock record but for the spare bits', without(r) == without(newest(s.page())[1]) and r != newest(s.page())[1])

    page = p.page()
    s, p = Flash(stock, h, page), Flash(patched, h, page)
    s.call(h['STOCK_LOADER']); p.call(h['STOCK_LOADER'])
    ok('restart: our settings are back', list(p.peek(own + 4, KEPT)) == mine)
    clean = bytearray(page)
    for i in range(SPARE, SPARE + KEPT):
        clean[n * RECORD + i] &= 1
    c = Flash(stock, h, bytes(clean))
    c.call(h['STOCK_LOADER'])
    diff = [i for i, (x, y) in enumerate(zip(s.ram(), c.ram())) if x != y]
    raw = h['A_PACKED'] - 0x20000000 - RECORD
    ok('back to the stock firmware: it reads this record as its own', all(raw + SPARE <= i < raw + SPARE + KEPT for i in diff))
    p.save()
    ok('and the patched one does not save again for nothing', p.page() == page)

    # fill the page: the firmware erases it and starts over
    e = Flash(patched, h, page)
    e.call(h['STOCK_LOADER'])
    cr, erased = 0x40023C10, []
    def wrote(u, access, address, size, value, _):
        if address == cr and value & 0x10002 == 0x10002:          # STRT and SER: erase sector SNB
            sector = value >> 3 & 15
            erased.append(sector)
            assert sector == 2, 'erases sector %d' % sector
            u.mem_write(0x08008000, b'\xff' * 0x4000)
    e.u.hook_add(UC_HOOK_MEM_WRITE, wrote, begin=cr, end=cr + 3)
    for i in range(SLOTS + 3):
        e.poke(h['A_POWER'], 10 * (i % 7))
        e.save()
    again = Flash(patched, h, e.page())
    again.call(h['STOCK_LOADER'])
    ok('%d more saves, %d erase(s) by the firmware: our settings are still there' % (SLOTS + 3, len(erased)), list(again.peek(own + 4, KEPT)) == mine and len(erased) > 0)

    # no record at all
    v = Flash(patched, h)
    v.call(h['STOCK_LOADER'])
    v.save()
    ok('a flash without any record: ours start at nothing set', list(v.peek(own + 4, KEPT)) == [0] * KEPT)
    return all(say)


if __name__ == '__main__':
    models = sys.argv[1:] or [m[:-2] for m in sorted(os.listdir(os.path.join(HERE, 'models'))) if m.endswith('.h')]
    bad = []
    for m in models:
        print(m)
        if not check(m):
            bad.append(m)
    sys.exit('FAILED: ' + ', '.join(bad) if bad else 0)
