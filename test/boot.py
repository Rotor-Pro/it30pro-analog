#!/usr/bin/env python3
"""Boot a whole flash in an ARM emulator and look at its screen.

  pip install unicorn pillow
  python3 test/boot.py [model ...] [--out DIR]

Godox's firmware runs from its first instruction: clocks, timers, settings, LVGL,
the boot logo, the main screen. What it sends to the display is caught and kept
as a picture. Then SET, the wheel and a finger are worked the way the hardware
does it. No part of the patch is stood in for: this is the finished image.

The chip is modelled just well enough: clocks are ready at once, transfers are
done at once, timers tick, nothing is ever on the shoe.
"""
import argparse, collections, os, struct, sys
from unicorn import *
from unicorn import arm_const
from unicorn.arm_const import *
from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, 'tools'), os.path.join(HERE, 'test')]
import build, emulate

TIMERS = {24: 0x40014000, 25: 0x40010000, 26: 0x40014800, 28: 0x40000000, 29: 0x40000400, 30: 0x40000800,
          50: 0x40000C00, 54: 0x40001000, 55: 0x40001400}
DMA = list(range(11, 18)) + [47] + list(range(56, 61)) + [68, 69, 70]
REGS = [getattr(arm_const, 'UC_ARM_REG_R%d' % i) for i in range(13)] + [UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR]


class Booted(emulate.Flash):
    def __init__(self, image, h, page=None):
        super().__init__(image, h, page)
        u = self.u
        self.irq, self.ticks, self.fault = set(), 0, None
        self.frame = Image.new('RGB', (320, 172))
        self.vectors = struct.unpack_from('<98I', image, 0)
        self.pins = {0: h['PORT_A']}                       # no USB, the radio answers
        self.level(h['PIN_POWER'], 0)                      # the power key is held while the flash starts
        self.flush = None
        u.hook_add(UC_HOOK_MEM_READ, self.reads, begin=0x40000000, end=0x4FFFFFFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.bit_band, begin=0x42000000, end=0x43FFFFFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.enables, begin=0xE000E100, end=0xE000E11F)
        u.hook_add(UC_HOOK_MEM_UNMAPPED, self.unmapped)
        for a in (h['STOCK_DELAY_MS'], h['STOCK_DELAY_US']):
            u.hook_add(UC_HOOK_CODE, self.ret, begin=a, end=a)
        u.hook_add(UC_HOOK_CODE, self.error, begin=h['STOCK_ERROR'], end=h['STOCK_ERROR'])
        u.hook_add(UC_HOOK_CODE, self.refreshes, begin=h['STOCK_REFRESH'], end=h['STOCK_REFRESH'])
        u.reg_write(UC_ARM_REG_SP, self.sp)
        self.pc = self.entry | 1

    def w(self, a):
        return struct.unpack('<I', self.u.mem_read(a, 4))[0]

    def ret(self, u, a, size, _):
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR) | 1)

    def unmapped(self, u, access, a, size, v, _):
        self.fault = 'access to %08x at %08x' % (a, u.reg_read(UC_ARM_REG_PC))
        return False

    def enables(self, u, access, a, size, v, _):
        self.irq.update((a - 0xE000E100) * 8 + i for i in range(32) if v >> i & 1)

    def bit_band(self, u, access, a, size, v, _):
        o = a - 0x42000000
        b, bit = 0x40000000 + (o // 32 & ~3), (o % 128) // 4
        u.mem_write(b, struct.pack('<I', self.w(b) | 1 << bit if v & 1 else self.w(b) & ~(1 << bit)))

    def reads(self, u, access, a, size, v, _):
        b = a & ~3
        x = y = self.w(b)
        if b == 0x40023800:   y = x & ~0x0A020002 | (x & 0x05010001) << 1      # oscillators: ready when on
        elif b == 0x40023808: y = x & ~0xC | (x & 3) << 2                      # the clock that was asked for
        elif b in (0x40023870, 0x40023874): y = x & ~2 | (x & 1) << 1
        elif b == 0x4000280C: y = x | 0x77                                     # clock chip
        elif b in (0x40013008, 0x40003808, 0x40003C08): y = 3                  # SPI
        elif b in (0x40012000, 0x40012100, 0x40012200): y = x | 2              # ADC
        elif b in (0x40026000, 0x40026004, 0x40026400, 0x40026404): y = 0x0C300C30
        elif b in (0x40011000, 0x40004400, 0x40004800): y = 0xC0               # serial: sent, nothing received
        elif 0x40020000 <= b < 0x40022000 and b & 0x3FF == 0x10: y = self.pins.get(b >> 10 & 7, 0xFFFF)
        if y != x:
            u.mem_write(b, struct.pack('<I', y))

    def error(self, u, a, size, _):
        """Error 9, "firmware error": the hot-shoe MCU does not answer. There is none here; any other error is real."""
        number = self.peek(self.h['A_ERROR']) & 15
        if number == 9:
            self.ret(u, a, size, _)
        else:
            self.fault = 'the firmware reports error %d' % number

    def refreshes(self, u, a, size, _):
        """LVGL is about to draw: from its display driver, learn where pictures go out."""
        if self.flush is None:
            driver = self.w(self.w(self.h['A_REFRESHED'] + 4))
            assert self.w(driver) == 172 << 16 | 320, 'not a 320 x 172 display'
            self.flush = self.w(driver + 0x14) & ~1
            u.hook_add(UC_HOOK_CODE, self.flushes, begin=self.flush, end=self.flush)

    def flushes(self, u, a, size, _):
        driver, area, pixels = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        x1, y1, x2, y2 = struct.unpack('<4h', u.mem_read(area, 8))
        n = (x2 - x1 + 1) * (y2 - y1 + 1)
        px = struct.unpack('<%dH' % n, u.mem_read(pixels, 2 * n))
        part = Image.new('RGB', (x2 - x1 + 1, y2 - y1 + 1))
        part.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in px])
        self.frame.paste(part, (x1, y1))
        u.mem_write(self.w(driver + 0xC) + 0x10, b'\0\0\0\0')                  # draw_buf->flushing
        self.ret(u, a, size, _)

    analog = (2500,) * 4                             # a good battery, nothing hot

    def measure(self):
        """The ADC's four channels, put into memory by DMA2 stream 0 over and over."""
        n, port, to = struct.unpack('<3I', self.u.mem_read(0x40026414, 12))
        if port == 0x4001204C and 0x20000000 <= to < 0x20020000:
            self.u.mem_write(to, struct.pack('<%dH' % n, *(self.analog * 16)[:n]))

    def interrupt(self, n):
        u, a = self.u, self.vectors[n]
        if not a:
            return
        save = [u.reg_read(r) for r in REGS]
        u.reg_write(UC_ARM_REG_SP, (save[13] - 0x80) & ~7)
        u.reg_write(UC_ARM_REG_LR, emulate.STOP | 1)
        u.reg_write(UC_ARM_REG_CPSR, save[-1] & ~0x0600FC00)                     # an exception does not inherit the If-Then state
        u.emu_start(a | 1, emulate.STOP, count=400000)
        if u.reg_read(UC_ARM_REG_PC) != emulate.STOP:
            self.fault = 'interrupt %d does not return' % n
        for r, v in zip(REGS, save):
            u.reg_write(r, v)

    def run(self, ticks, until=None, step=9000):
        u = self.u
        for _ in range(ticks):
            try:
                u.emu_start(self.pc, 0, count=step)
            except UcError as e:
                self.fault = self.fault or '%s at %08x' % (e, u.reg_read(UC_ARM_REG_PC))
            if self.fault:
                raise SystemExit('FAULT: ' + self.fault)
            self.pc = u.reg_read(UC_ARM_REG_PC) | 1
            if u.reg_read(UC_ARM_REG_PRIMASK) & 1:
                continue
            self.ticks += 1
            self.measure()
            self.interrupt(15)
            for n, b in TIMERS.items():
                if n in self.irq and self.w(b + 0xC) & 1:
                    u.mem_write(b + 0x10, struct.pack('<I', self.w(b + 0x10) | 1))
                    self.interrupt(16 + n)
            for n in DMA:
                if n in self.irq:
                    self.interrupt(16 + n)
            if until and until():
                return True
        return not until


    def level(self, pin, high):
        """Put an input (port << 4 | bit) high or low."""
        port, bit = pin >> 4, 1 << (pin & 15)
        old = self.pins.get(port, 0xFFFF)
        self.pins[port] = old | bit if high else old & ~bit

    # ---- what a hand does

    def wheel(self, clicks):
        """Positive as the firmware's "up". It has two contacts."""
        for _ in range(abs(clicks)):
            for pins in ((1, 0, 2, 3) if clicks > 0 else (2, 0, 1, 3)):
                self.level(self.h['PIN_WHEEL_A'], pins & 1)
                self.level(self.h['PIN_WHEEL_B'], pins >> 1)
                self.run(12)                                   # no quicker: this chip is much slower than the real one, and busy while it draws
            self.run(60)

    def set(self):
        self.level(self.h['PIN_SET'], 0)
        self.run(450)                                              # the firmware looks about every 300 ticks
        self.level(self.h['PIN_SET'], 1)
        self.run(450)

    def hold(self, ticks=1600):
        """SET held down a while, then let go."""
        self.level(self.h['PIN_SET'], 0)
        self.run(ticks)
        self.level(self.h['PIN_SET'], 1)
        self.run(700)

    def menu(self):
        """The MENU key. The key scan only takes a key that is down alone: the power key (A 0) has to be up."""
        self.level(self.h['PIN_POWER'], 1)
        self.level(self.h['PIN_MENU'], 1)
        self.run(100)
        self.level(self.h['PIN_MENU'], 0)
        self.run(150)
        self.level(self.h['PIN_MENU'], 1)
        self.run(700)

    def ours(self):
        """Whether our screen is up: the patch's first widget, behind the stock value box, is shown."""
        box = self.w(self.h['A_VALUE_BOX'])
        paper = box and self.w(box + 0x10)
        return bool(paper) and not self.w(paper + 0x1C) & 1

    def game(self):
        """struct game of patch/bounce.h, as far as it is needed here."""
        b = bytes(self.u.mem_read(self.h['OWN_RAM'] + 0x40, 92))
        return dict(need=b[17], phase=b[42], stage=b[43], shots=b[45], aim=struct.unpack_from('<b', b, 58)[0])

    def finger(self, *path):
        """Put a finger down at the first point, move it over the others, lift it."""
        h, u = self.h, self.u
        read = self.w(self.w(self.w(h['A_FINGER'])) + 4) & ~1       # device -> driver -> read_cb
        left = list(path)

        def answer(u, a, size, _):
            """One point further at every read, as a moving finger is; then nothing."""
            data, down = u.reg_read(UC_ARM_REG_R1), bool(left)
            u.mem_write(data, struct.pack('<hh', *(left.pop(0) if left else path[-1])))
            u.mem_write(data + 0xE, bytes([down, 0]))
            self.ret(u, a, size, _)
        hook = u.hook_add(UC_HOOK_CODE, answer, begin=read, end=read)
        u.ctl_flush_tb()                                           # the emulator has that routine translated already
        self.run(6000, lambda: not left)
        self.run(400)
        u.hook_del(hook)

    def swipe(self, up):
        self.finger(*[(160, y) for y in (range(150, 40, -10) if up else range(40, 150, 10))])

    def settings(self, up):
        """Our settings page up, or down again. LVGL lets about one in twenty of these fingers pass without calling it a
        swipe, on the stock screens too; then a hand does it again."""
        for _ in range(3):
            if self.own()['page'] != up:
                self.swipe(up)
        assert self.own()['page'] == up, 'three swipes, and nothing'

    def awake(self):
        """The flash goes to sleep a minute after the last click of the wheel; a simulated finger does not count."""
        self.wheel(1)
        self.wheel(-1)

    def start(self, mode=1):
        """From power-on to the main screen in a mode (0 TTL, 1 M, 2 Multi); True when it is there."""
        self.run(12000, lambda: self.peek(self.h['A_SCREEN_NO']) == self.h['UNLOCK'])        # "slide right or turn the dial to unlock"
        self.run(200)
        self.poke(self.h['A_FLASH_MODE'], self.peek(self.h['A_FLASH_MODE']) & ~3 | mode)
        for _ in range(8):
            self.wheel(1)
            if self.w(self.h['A_VALUE_BOX']):
                return self.run(3000, lambda: not self.peek(self.h['A_LOCKS']) & 2)   # surplus clicks are ignored for a while
        return False


    def tap(self, x, y):
        self.finger((x, y), (x, y))

    def drag(self, x, y, dx):
        n = abs(dx) // 6
        self.finger(*[(x + dx * i // n, y) for i in range(n + 1)])

    # ---- what the patch knows (patch/ui.c: state)

    def own(self):
        mark, k0, k1, k2, k3, k4, total, sel, page, line, _, _, play = struct.unpack('<I10BhB', self.u.mem_read(self.h['OWN_RAM'], 17))
        return dict(film=k0 & 31, light=k0 >> 5 & 1, thirds=k0 >> 6 & 1, stop=k1 & 15, sliders=~k1 >> 6 & 1, touch=k1 >> 5 & 1,
                    comp=((k2 & 31) + 1) // 2 if k2 & 1 else -((k2 & 31) // 2), units=k2 >> 5, ignore=k4 & 1, sum=total, sel=sel, page=page, line=line, play=play, best=k3, power=self.peek(self.h['A_POWER']))


def stock_screens(b):
    """Pictures of everything that must look as Godox made it."""
    h, out = b.h, {}
    def shot(name):
        b.run(900)
        out[name] = b.frame.copy()
    shot('main screen')
    b.wheel(2)
    shot('two clicks up')
    b.set()
    b.wheel(-1)
    shot('SET, one down')
    b.finger(*[(160, y) for y in range(5, 160, 10)])
    shot("Godox's panel pulled down")
    b.menu()
    shot('MENU: the panel goes')
    b.menu()
    shot('MENU: the panel comes')
    return out


def different(a, b):
    return sum(x != y for x, y in zip(a.getdata(), b.getdata()))


def check(model, out):
    h, _ = build.header(model)
    stock, patched = build.stock(model), build.patch(model, 6, 6, True)[0]
    good, shots = [], []

    def ok(what, fine):
        good.append(bool(fine))
        print('  %s %s' % ('ok ' if fine else '***', what))

    # 1. what is not ours looks exactly as it did
    for name, mode, camera in (('TTL', 0, 0), ('Multi', 2, 0), ('M with a camera on the shoe', 1, 1)):
        seen = []
        for image in (stock, patched):
            b = Booted(image, h)
            if camera:
                # the shoe's packets would set this again and again
                b.measure = lambda b=b: (Booted.measure(b), b.poke(h['A_CAMERA'], 1))
            if not b.start(mode):
                raise SystemExit('the main screen does not come up')
            seen.append((stock_screens(b), b.peek(h['A_POWER'])))
        (a, pa), (c, pc) = seen
        n = {k: different(a[k], c[k]) for k in a}
        ok('%s: %d screens, every pixel as in the stock firmware%s' % (name, len(a), '' if not any(n.values()) else ' -- ' + str(n)), not any(n.values()))
        ok('%s: the wheel does the same (power byte 70 -> %d)' % (name, pa), pa == pc and (pa != 70 or mode != 1))
        shots.append((name, c['main screen']))

    # 2. ours
    b = Booted(patched, h)
    b.start()
    b.poke(h['A_LOCKS'], b.peek(h['A_LOCKS']) | 2)
    b.wheel(1)
    ok('M: a click right after unlocking changes nothing, as in the stock firmware', b.own()['power'] == 70)
    b.run(3000, lambda: not b.peek(h['A_LOCKS']) & 2)
    def shot(name):
        b.run(700)
        shots.append((name, b.frame.copy()))
    b.run(700)
    b.wheel(3)
    ok('M: three clicks up are three stops more', b.own()['power'] == 40)
    shot('M')
    b.set(); b.wheel(-2)
    ok('SET, two down: f/4, the power stays', b.own()['stop'] == 4 and b.own()['power'] == 40)
    b.set(); b.wheel(1)
    ok('SET, one up: farther, the power follows', b.own()['sel'] == 2 and b.own()['power'] == 30)
    b.wheel(9)
    ok('nine more: it ends where the flash does, at full power', b.own()['power'] == 0 and b.own()['sum'] == 3 * b.own()['stop'])
    b.wheel(-3)
    ok('and comes back at once', b.own()['power'] == 30)
    shot('the distance selected')
    sel = b.own()['sel']
    b.hold()
    ok('SET held: the settings, and the selection did not move', b.own()['page'] == 1 and b.own()['sel'] == sel)
    b.hold()
    ok('SET held again: back to the calculator', b.own()['page'] == 0)
    b.poke(h['A_LOCKED'], 1); b.run(300)
    kept = (b.own()['page'], b.own()['sel'], b.own()['sum'], b.own()['power'])
    b.set(); b.wheel(2); b.level(h['PIN_SET'], 0); b.run(1200); b.level(h['PIN_SET'], 1); b.run(600)
    ok("locked: SET, the dial and a held SET leave ours alone (Godox's lock decides)", (b.own()['page'], b.own()['sel'], b.own()['sum'], b.own()['power']) == kept)
    b.poke(h['A_LOCKED'], 0); b.run(600)
    b.settings(True)
    ok('swipe up: the settings', b.own()['page'] == 1)
    shot('settings')
    b.wheel(3)
    ok('film speed, three up: ISO 800', b.own()['film'] == 16)
    b.set(); b.set(); b.wheel(1)
    o = b.own()
    ok('compensation, one up: +1 stop, the distance stays, the power gives it', o['comp'] == 3 and o['power'] == 20)
    shot('compensation')
    ok('it comes with the sliders', o['sliders'])
    b.set(); b.wheel(1)
    ok('layout: the table', not b.own()['sliders'])
    b.settings(False); shot('the table'); b.settings(True)
    while b.own()['line'] != 3:
        b.set()
    b.wheel(1); b.set(); b.wheel(1); b.set(); b.wheel(1)
    o = b.own()
    ok('layout back, screen, touch switched', o['sliders'] and o['light'] and o['touch'])
    shot('light, touch on')
    b.settings(False)
    ok("swipe down: back, and Godox's panel stays away", b.own()['page'] == 0)
    shot('sliders, light')
    b.awake()
    before = b.own()
    b.drag(130, 34, 60)
    o = b.own()
    ok('touch: the power strip dragged one step right', o['sel'] == 0 and o['power'] == before['power'] - 10)
    b.tap(290, 86)
    ok('touch: a tap on the aperture two to the right', b.own()['stop'] == before['stop'] + 2 and b.own()['sel'] == 1)
    shot('sliders after touch')
    b.settings(True); b.tap(240, 97)
    ok('touch: a tap on Screen: dark again', not b.own()['light'])
    b.drag(150, 69, -40)
    ok('touch: the compensation slider dragged to minus', b.own()['comp'] < 0)
    b.tap(80, 97)
    ok('touch: a tap on Layout: the table', not b.own()['sliders'])
    b.tap(240, 125)
    ok('touch: a tap on Units: feet', b.own()['units'] == 1)
    b.settings(False); shot('the table, in feet'); b.settings(True)
    b.tap(240, 125)
    ok('once more: meters', b.own()['units'] == 2)
    b.tap(80, 125)
    ok('touch: a tap on Touch turns it off', not b.own()['touch'])
    while b.own()['line'] != 6:
        b.set()
    b.wheel(1)
    ok("units with the wheel: feet, and the firmware's own flag is left alone", b.own()['units'] == 1 and b.peek(h['A_FEET']) == 0)
    b.set(); b.wheel(1)
    ok('On a TTL camera: Calculator', b.own()['ignore'] == 1 and b.own()['line'] == 7)
    b.settings(False)
    b.poke(h['A_CAMERA'], 1); b.run(1500)
    ok('with it, a camera on the shoe leaves our screen up', b.ours())
    b.poke(h['A_CAMERA'], 0); b.run(900)
    b.settings(True)
    while b.own()['line'] != 7:
        b.set()
    b.wheel(1); b.settings(False)
    b.poke(h['A_CAMERA'], 1); b.run(1500)
    ok('set back to Godox, the camera brings Godox\'s screen again', b.own()['ignore'] == 0 and not b.ours())
    b.poke(h['A_CAMERA'], 0); b.run(1500)
    kept = b.own()
    b.tap(80, 97)
    ok('and then nothing reacts to a tap', b.own() == kept)
    shot('touch off')
    b.settings(False)
    b.awake()

    # 3. the game, one click past ISO 6400
    b.settings(True)
    film = b.own()['film']
    while b.own()['line']:
        b.set()
    b.wheel(25 - film)
    ok('ISO 6400 is still a film speed', b.own()['film'] == 25 and not b.own()['play'])
    b.wheel(1)
    shot('one click past ISO 6400')
    ok('one click past it: Bounce is offered, and has not started', b.own()['play'] == 1)
    b.wheel(-1)
    ok('a click back: ISO 6400 again', b.own()['play'] == 0 and b.own()['film'] == 25)
    b.wheel(1); b.settings(False)
    ok('found, but not played: the film speed is what it was before', b.own()['play'] == 0 and b.own()['film'] == film)
    b.settings(True); b.wheel(26 - film); b.set()
    ok('SET starts it', b.own()['play'] == 2)
    shot('Bounce')
    power = b.own()['power']
    b.wheel(4)
    ok('the wheel tilts the flash, and leaves the power alone', b.game()['aim'] == 4 and b.own()['power'] == power)
    b.set(); b.run(2500)
    ok('SET fires: one shot taken', b.game()['shots'] == 1)
    b.swipe(False); b.swipe(True)
    ok("a swipe does nothing in the game; Godox's panel stays away", b.own()['play'] == 2 and b.own()['page'] == 0)
    b.menu()
    ok('MENU: out of it, with the film speed from before', b.own()['play'] == 0 and b.own()['film'] == film and b.own()['page'] == 0)
    shot('after MENU')
    b.menu()
    shot("MENU again: Godox's panel")
    b.run(900)
    s = Booted(stock, h)                                       # a stock flash in the same mode
    s.start(); s.run(600); s.menu(); s.run(1600)
    ok("MENU again: Godox's panel, pixel for pixel", not different(b.frame, s.frame))
    b.menu()
    b.settings(True); b.wheel(26 - film); b.set(); b.run(600)
    while b.game()['shots'] < 12:                              # shots into the blue: what counts is the end
        n = b.game()['shots']
        b.set()
        b.run(6000, lambda: b.game()['shots'] > n or b.game()['phase'] == 3)
        b.run(6000, lambda: b.game()['phase'] in (0, 3))
        b.run(500)
    b.run(400)
    b.poke(h['OWN_RAM'] + 7, 47)                               # a best score, whatever was shot
    shot('the contact sheet')
    ok('twelve shots, and the contact sheet', b.game()['phase'] == 3)
    b.poke(h['A_CAMERA'], 1); b.run(300)
    ok('a camera on the shoe ends it', b.own()['play'] == 0)
    b.poke(h['A_CAMERA'], 0); b.run(600)
    b.settings(True)                                           # Calculator once more, to see it survive power-off
    while b.own()['line'] != 7:
        b.set()
    b.wheel(1); b.settings(False); b.run(600)
    kept = b.own()
    b.wheel(1); b.wheel(-1)                                    # something for the firmware to save
    b.run(4000)                                                # the firmware's own countdown, then its saver
    again = Booted(patched, h, b.page())
    again.start()
    a = again.own()
    lost = {k: (kept[k], a[k]) for k in ('film', 'light', 'thirds', 'stop', 'sliders', 'touch', 'comp', 'units', 'ignore', 'power', 'best') if a[k] != kept[k]}
    ok('switched off and on: everything set is still set' + (' -- before, after: %s' % lost if lost else ''), not lost and a['best'] == 47 and a['ignore'] == 1)
    again.run(900)
    shots.append(('after a restart', again.frame.copy()))
    if out:
        W = 2
        sheet = Image.new('RGB', (W * 650 + 10, (len(shots) + W - 1) // W * 354 + 10), (70, 70, 70))
        for i, (_, im) in enumerate(shots):
            sheet.paste(im.resize((640, 344), Image.NEAREST), (10 + i % W * 650, 10 + i // W * 354))
        sheet.save(os.path.join(out, model + '.png'))
    return all(good)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('models', nargs='*')
    a.add_argument('--out', help='a folder for pictures of every step')
    a = a.parse_args()
    models = a.models or [m[:-2] for m in sorted(os.listdir(os.path.join(HERE, 'models'))) if m.endswith('.h')]
    bad = []
    for m in models:
        print(m, flush=True)
        if not check(m, a.out):
            bad.append(m)
    sys.exit('FAILED: ' + ', '.join(bad) if bad else 0)
