#!/usr/bin/env python3
"""Bounce on its own: the game's ARM code in an emulator, without the rest of the flash.

  pip install unicorn pillow; needs the build tools and firmware/iT30ProF_V1.02.bin (for Godox's letters)
  python3 test/bounce.py [--out DIR]

Plays whole games with a player that knows the answer, and checks that what is painted piece by piece is what
painting everything would give: a part the game forgot to ask for shows up as a difference. Counts instructions, too.
"""
import argparse, os, re, struct, subprocess, sys, tempfile
from unicorn import *
from unicorn.arm_const import *
from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, 'tools')]
import build

MODEL = 'iT30ProF_V1.02'
CODE, RAM, GAME, CANVAS, PIXELS, STOP = 0x08100000, 0x20000000, 0x20000000, 0x20001000, 0x20002000, 0x08000100
GLUE = r'''
#include "bounce.c"
volatile struct { int n; short a[60][4]; } dirt __attribute__((section(".dirt")));
void bounce_dirty(int x0, int y0, int x1, int y1)
{
    int i = dirt.n++;
    if (i < 60) dirt.a[i][0] = x0, dirt.a[i][1] = y0, dirt.a[i][2] = x1, dirt.a[i][3] = y1;
}
int size_of_game(void) { return sizeof(game); }
__attribute__((noinline)) int tells(const room *r, int aim, u32 t) { return shoot(r, aim, t); }
'''


class Alone:
    def __init__(self):
        head = os.path.join(HERE, 'models', MODEL + '.h')
        cc = ['clang', '--target=armv7em-none-eabi', '-mcpu=cortex-m4', '-mthumb', '-mfloat-abi=soft', '-Os', '-ffreestanding', '-fno-builtin',
              '-I', os.path.join(HERE, 'patch'), '-include', head]
        with tempfile.TemporaryDirectory() as td:
            f = lambda n: os.path.join(td, n)
            open(f('glue.c'), 'w').write(GLUE)
            open(f('ld'), 'w').write('SECTIONS { . = 0x%X; .text : { *(.text .text.* .rodata .rodata.*) } /DISCARD/ : { *(.ARM.*) } . = 0x20000800; .dirt : { *(.dirt) } }' % CODE)
            subprocess.run(cc + ['-c', f('glue.c'), '-o', f('g.o')], check=True)
            subprocess.run([build.binutils('ld.bfd'), '-e', '0', '-T', f('ld'), '-o', f('e'), f('g.o')], check=True)
            subprocess.run([build.binutils('objcopy'), '-O', 'binary', '-j', '.text', f('e'), f('bin')], check=True)
            names = subprocess.run([build.binutils('nm'), f('e')], check=True, capture_output=True, text=True).stdout
            text = open(f('bin'), 'rb').read()
        self.at = {n: int(a, 16) for a, n in re.findall(r'^(\w+) \w (\w+)$', names, re.M)}
        self.size = len(text)
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.mem_map(0x08000000, 0x200000); u.mem_map(RAM, 0x20000)
        u.mem_write(build.BASE, build.stock(MODEL)); u.mem_write(CODE, text)
        self.screen = Image.new('RGB', (320, 172)); self.now = 1000; self.cost = {}
        self.n = 0
        u.hook_add(UC_HOOK_BLOCK, self._block)

    def _block(self, u, a, size, _):
        self.n += size // 2                                    # halfwords: a little more than the instructions

    def call(self, name, *args):
        u = self.u
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            u.reg_write(r, v & 0xFFFFFFFF)
        u.reg_write(UC_ARM_REG_SP, RAM + 0x1FF00); u.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.n = 0
        u.emu_start(self.at[name] | 1, STOP)
        self.cost[name] = max(self.cost.get(name, 0), self.n)
        return u.reg_read(UC_ARM_REG_R0)

    def seed(self, v): self.u.mem_write(GAME, struct.pack('<I', v))

    def paint(self, x0, y0, x1, y1):
        """One piece, as LVGL asks for it: the buffer holds just that piece."""
        w, h = x1 - x0 + 1, y1 - y0 + 1
        self.u.mem_write(PIXELS, b'\xAA' * (2 * w * h + 64))
        self.u.mem_write(CANVAS, struct.pack('<I7i', PIXELS, x0, y0, w, x0, y0, x1, y1))
        self.call('bounce_paint', GAME, CANVAS)
        raw = bytes(self.u.mem_read(PIXELS, 2 * w * h + 64))
        assert raw[2 * w * h:] == b'\xAA' * 64, 'painted past the end of the buffer'
        im = Image.new('RGB', (w, h))
        im.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in struct.unpack('<%dH' % (w * h), raw[:2 * w * h])])
        return im

    def refresh(self):
        """What LVGL would do: paint what the game has asked for since the last time."""
        d = self.at['dirt']
        n, = struct.unpack('<i', self.u.mem_read(d, 4))
        assert n <= 60, 'too many pieces'
        for i in range(n):
            x0, y0, x1, y1 = struct.unpack('<4h', self.u.mem_read(d + 4 + 8 * i, 8))
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, 319), min(y1, 171)
            if x0 <= x1 and y0 <= y1:
                self.screen.paste(self.paint(x0, y0, x1, y1), (x0, y0))
        self.u.mem_write(d, b'\0\0\0\0')

    def frame(self, ms=25):
        self.now += ms
        self.call('bounce_frame', GAME, self.now)
        self.refresh()

    # struct game and struct room, as in patch/bounce.h
    def g(self):
        b = bytes(self.u.mem_read(GAME, 128))
        o = 16
        kind, need, boards, cloths, x, y = struct.unpack_from('<4B2h', b, o)
        o += 8 + 2 * 6 + 2 * 3
        phase, stage, tries, shots = b[o:o + 4]
        film = list(b[o + 4:o + 16])
        aim = struct.unpack_from('<b', b, o + 16)[0]
        return dict(kind=kind, need=need, boards=boards, cloths=cloths, x=x, y=y, phase=phase, stage=stage, tries=tries, shots=shots, film=film, aim=aim,
                    touched=b[o + 19], n=b[o + 22], fate=b[o + 23])

    def set(self): self.call('bounce_set', GAME, self.now)

    def tells(self, aim):
        """What a shot at this aim would give now: bounces, or -1."""
        r = self.call('tells', GAME + 16, aim, self.now)
        return r - (1 << 32) if r >> 31 else r


AIMING, FLYING, LOOKING, OVER = range(4)


def different(a, b):
    return sum(x != y for x, y in zip(a.getdata(), b.getdata()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out')
    a = p.parse_args()
    good, shots = [], []

    def ok(what, fine):
        good.append(bool(fine))
        print('  %s %s' % ('ok ' if fine else '***', what))
    t = Alone()
    ok('the game is %d bytes of code and pictures, and keeps %d bytes of state' % (t.size, t.call('size_of_game')), t.call('size_of_game') <= 0x1C0)
    worst, wrong, kinds = 0, [], set()
    results = {}
    for game, plan in ((1, 'right'), (2, 'mixed'), (3, 'wild')):
        t.seed(game * 7919)
        t.call('bounce_start', GAME, t.now); t.refresh()
        steps, g = 0, t.g()
        while g['phase'] != OVER and steps < 20000:
            steps += 1
            t.frame()
            g = t.g()
            if steps % 6 == 0:                                 # what is on the screen now, against everything painted anew
                d = different(t.screen, t.paint(0, 0, 319, 171))
                if d:
                    wrong.append((game, steps, g['phase'], d))
                    if a.out and len(wrong) == 1:
                        t.screen.save(os.path.join(a.out, 'bounce-wrong-screen.png')); t.paint(0, 0, 319, 171).save(os.path.join(a.out, 'bounce-wrong-full.png'))
            if g['phase'] == AIMING and steps % 40 == 0:
                want = [x for x in range(-36, 37) if t.tells(x) == g['need']]
                if plan == 'right' and not want:
                    continue
                aim = want[len(want) // 2] if want and (plan == 'right' or (plan == 'mixed' and (g['shots'] + g['tries']) % 3)) else (g['shots'] * 17 + game * 5) % 73 - 36
                for _ in range(80):
                    if t.g()['aim'] == aim:
                        break
                    t.call('bounce_dial', GAME, 1 if t.g()['aim'] < aim else -1, t.now); t.frame(100)
                for _ in range(8):
                    t.frame()
                if game == 1 and g['shots'] in (0, 1, 5, 9): shots.append(t.screen.copy())
                t.set()
                for _ in range(22): t.frame(); kinds.add(t.g()['phase'])
                if game == 1 and g['shots'] in (1, 5, 9): shots.append(t.screen.copy())
                if g['shots'] in (2, 5) :
                    for _ in range(60): t.frame()
                    if t.g()['phase'] == LOOKING: shots.append(t.screen.copy())
        shots.append(t.screen.copy())
        g = t.g()
        results[plan] = (t.call('bounce_score', GAME) * 10, sum(f >> 6 != 3 for f in g['film']), g['stage'])
        for _ in range(32): t.frame()                          # it does not listen at once: SET may still be going down from before
        t.set(); t.frame()
        ok('%s player: %d points, %d of 12 good, got to room %d; SET starts another' % ((plan,) + results[plan]), g['phase'] == OVER and t.g()['shots'] == 0 and t.g()['phase'] == AIMING)
    ok('the player who knows the answer has 12 of 12' , results['right'][1] == 12 and results['right'][0] >= 1100)
    ok('every picture put together from pieces is the whole picture' + ('' if not wrong else ' -- ' + str(wrong[:6]) + ' of %d' % len(wrong)), not wrong)
    ms = lambda n: t.cost[n] * 2 / 168000                      # two cycles an instruction, on the safe side
    ok('time: a room %.0f ms at the most, a whole picture %.0f ms' % (ms('bounce_start') if ms('bounce_start') > ms('bounce_frame') else ms('bounce_frame'), ms('bounce_paint')),
       max(ms('bounce_start'), ms('bounce_frame')) < 300)
    print('      dearest calls, in halfwords of code:', {k: v for k, v in sorted(t.cost.items())})
    if a.out:
        W = 3
        sheet = Image.new('RGB', (W * 330 + 5, (len(shots) + W - 1) // W * 182 + 5), (70, 70, 70))
        for i, im in enumerate(shots):
            sheet.paste(im, (5 + i % W * 330, 5 + i // W * 182))
        sheet.save(os.path.join(a.out, 'bounce.png'))
    sys.exit(0 if all(good) else 'FAILED')


if __name__ == '__main__':
    main()
