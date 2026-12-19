#!/usr/bin/env python3
"""The same random hands on the stock firmware and on the patched one, picture by picture.

  python3 test/monkey.py iT32_V1.18 [seed [steps]]

Outside our screen (M, nothing on the shoe, the main screen) both must show the same and hold the same power and mode.
"""
import os, random, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, 'tools'), os.path.join(HERE, 'test')]
import boot, build

model, seed, steps = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, int(sys.argv[3]) if len(sys.argv) > 3 else 40
h, _ = build.header(model)
image = open(os.path.join(HERE, 'out', '%s_analog_v%d.bin' % (model, build.VERSION)), 'rb').read()
control = os.environ.get('CONTROL')                            # the stock firmware against itself, so many ticks later
a, b = boot.Booted(build.stock(model), h), boot.Booted(build.stock(model) if control else image, h)
r, bad, seen, ours = random.Random(seed), 0, set(), 0
for x in (a, b):
    x.start(seed % 3)                                          # TTL, M or Multi to begin with
    x.run(600)
if control:
    b.run(int(control))
mine = lambda x: x.peek(h['A_SCREEN_NO']) == 0 and x.peek(h['A_FLASH_MODE']) & 3 == 1 and not x.peek(h['A_CAMERA'])
for n in range(steps):
    if mine(b):
        a.poke(h['A_POWER'], b.peek(h['A_POWER']))              # ours keeps the power on the steps in use: whole stops, unless set to thirds
        ours += 1                                              # our page: step off it the stock way, with MENU or another mode
        what = r.choice([('menu',), ('mode', r.choice([0, 2])), ('camera', 1)])
    else:
        what = r.choice([('wheel', r.choice([-3, -1, 1, 2])), ('set',), ('menu',), ('tap', r.randrange(10, 310), r.randrange(8, 165)),
                         ('tap', r.randrange(10, 310), r.randrange(8, 165)), ('swipe', r.random() < .5), ('mode', r.randrange(3)), ('camera', r.randrange(2))])
    for x in (a, b):
        if what[0] == 'mode':
            x.poke(h['A_FLASH_MODE'], x.peek(h['A_FLASH_MODE']) & ~3 | what[1])
        elif what[0] == 'camera':
            x.poke(h['A_CAMERA'], what[1])
        else:
            if what[0] == 'wheel' and not os.environ.get('QUICK'):     # click by click: how many quick ones count depends on when they are looked at
                for _ in range(abs(what[1])):
                    x.wheel(1 if what[1] > 0 else -1)
                    x.run(400)
            else:
                getattr(x, what[0])(*what[1:])
        x.run(900)
    state = [(x.peek(h['A_SCREEN_NO']), x.peek(h['A_FLASH_MODE']), x.peek(h['A_POWER']), x.peek(h['A_CAMERA'])) for x in (a, b)]
    seen.add(state[1][0])
    if mine(a) and mine(b):
        continue                                               # ours is up: meant to look different
    if a.frame.tobytes() != b.frame.tobytes():
        for x in (a, b):
            x.run(1500)                                        # one of them may still have been moving
    if a.frame.tobytes() != b.frame.tobytes() or state[0] != state[1]:
        bad += 1
        print('  *** step %d, %s: stock %s, patched %s' % (n, what, *state), flush=True)
        a.frame.save('/tmp/m_%s_%d_stock.png' % (model, n)); b.frame.save('/tmp/m_%s_%d_ours.png' % (model, n))
        break
print('  %s seed %d: %d steps, screens %s, on our own page %d times' % ('***' if bad else 'ok ', seed, n + 1, sorted(seen), ours))
sys.exit(bad)
