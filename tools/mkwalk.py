#!/usr/bin/env python3
"""Record the way into update mode, for the installer page's walkthrough.

  python3 tools/mkwalk.py        # needs firmware/iT30ProF_V1.02.bin, unicorn and pillow; takes a few minutes

Godox's stock firmware is booted in the emulator of test/boot.py and operated as a hand would: swipe down for the
panel, tap the list icon, swipe to Device Info, tap it, plug in the cable, tap Upgrade. Every picture the firmware
draws on the way is kept, with where the finger was. That gives

  docs/img/walk.png             all pictures, 320 x 172 each, ten to a row
  docs/installer/walk-data.js   the order: [picture, finger x, finger y, step, samples of 25 ticks], finger -1 = lifted

The firmware draws one picture per reading of the finger, so the finger moves in small steps: about 48 pictures
per swipe. What the flash shows after Upgrade is its bootloader, which is not in the update file and so not here.
"""
import json, os, struct, sys
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R1
from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, 'tools'), os.path.join(HERE, 'test')]
import build, boot

MODEL = 'iT30ProF_V1.02'
IDLE = 0x200000A8          # in this firmware: 20 ms steps since the last key or touch; the flash sleeps at one minute
COLS = 10


def main():
    h, _ = build.header(MODEL)
    b = boot.Booted(build.stock(MODEL), h)
    up = lambda: b.finger(*[(160, y) for y in range(150, 40, -10)])
    coarse = [(x, 90) for x in range(280, 40, -12)]

    # Not recorded: unlock, switch the flash to English (a new one is in Chinese), leave the list at its first
    # page, go back to the main screen.
    assert b.start(1), 'the main screen does not come up'
    b.run(300)
    b.finger(*[(160, y) for y in range(5, 160, 10)])
    b.tap(237, 45)
    for _ in range(4):
        b.finger(*coarse)
    b.tap(160, 75); b.run(200)
    assert b.peek(h['A_SCREEN_NO']) == 4, 'not at the language page'
    b.tap(160, 122); b.run(200)
    up(); b.run(200)
    for _ in range(4):
        b.finger(*coarse[::-1])
    up(); b.run(600)
    assert b.peek(h['A_SCREEN_NO']) == 0, 'not back at the main screen'
    # The flash switches itself off some time after the last key, whatever the screen is touched. One click of the
    # wheel up and one down, and that time starts again with the power as it was.
    b.wheel(1); b.run(300); b.wheel(-1); b.run(900)

    frames, index, line = [], {}, []

    def awake():
        """A finger on the real screen keeps the flash awake. Ours enters above the touch driver, so say it here."""
        b.u.mem_write(IDLE, b'\0\0')

    def sample(pos, step):
        key = b.frame.tobytes()
        if key not in index:
            index[key] = len(frames)
            frames.append(b.frame.copy())
        e = [index[key], pos[0] if pos else -1, pos[1] if pos else -1, step]
        if line and line[-1][:4] == e:
            line[-1][4] += 1
        else:
            line.append(e + [1])

    def idle(step, ticks):
        for _ in range(ticks // 25):
            b.run(25)
            sample(None, step)
        awake()

    def gesture(path, step, after=700):
        read = b.w(b.w(b.w(h['A_FINGER'])) + 4) & ~1               # device -> driver -> read_cb
        todo, pos = list(path), [path[0]]

        def answer(u, a, size, _):
            data, down = u.reg_read(UC_ARM_REG_R1), bool(todo)
            p = todo.pop(0) if todo else path[-1]
            pos[0] = p if down else None
            u.mem_write(data, struct.pack('<hh', *p))
            u.mem_write(data + 0xE, bytes([down, 0]))
            b.ret(u, a, size, _)
        hook = b.u.hook_add(UC_HOOK_CODE, answer, begin=read, end=read)
        b.u.ctl_flush_tb()
        n = 0
        while pos[0] is not None and n < 600:
            b.run(25)
            sample(pos[0], step)
            n += 1
        b.u.hook_del(hook)
        awake()
        idle(step, after)
        print('step %d: screen %d, %d pictures' % (step, b.peek(h['A_SCREEN_NO']), len(frames)), flush=True)

    idle(0, 300)
    gesture([(160, y) for y in range(5, 160, 5)], 0)               # swipe down: the panel
    gesture([(237, 45)] * 3, 1)                                    # the list icon
    for _ in range(5):
        gesture([(x, 90) for x in range(280, 40, -6)], 2, 350)     # to the last page
    gesture([(160, 75)] * 3, 3)                                    # Device Info
    assert b.peek(h['A_SCREEN_NO']) == 7, 'not at Device Info'
    b.pins[0] = 0x0000                                             # the cable: port A bit 6 low
    idle(4, 3400)                                                  # the Upgrade button comes about 2 s later
    try:
        gesture([(160, 125)] * 3, 5, 1500)                         # Upgrade; the firmware then resets
    except SystemExit:
        sample(None, 5)

    sheet = Image.new('RGB', (320 * COLS, 172 * ((len(frames) + COLS - 1) // COLS)))
    for i, f in enumerate(frames):
        sheet.paste(f, (320 * (i % COLS), 172 * (i // COLS)))
    png = os.path.join(HERE, 'docs', 'img', 'walk.png')
    sheet.save(png, optimize=True)
    data = {'cols': COLS, 'frames': len(frames), 'line': line}
    open(os.path.join(HERE, 'docs', 'installer', 'walk-data.js'), 'w').write(
        '// Made by tools/mkwalk.py: the pictures of docs/img/walk.png in order. Do not edit: run the tool.\n'
        '// line: [picture, finger x, finger y, step, samples]; finger -1 = lifted.\n'
        'const WALK = %s;\n' % json.dumps(data, separators=(',', ':')))
    print('%d pictures, %d entries, %d bytes' % (len(frames), len(line), os.path.getsize(png)))


if __name__ == '__main__':
    main()
