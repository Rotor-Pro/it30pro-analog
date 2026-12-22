# How the patch works

[`patch/ui.c`](../patch/ui.c) is everything the screen shows and does, and [`patch/entry.S`](../patch/entry.S) is the
thin layer between it and the stock code. (A third, [`patch/bounce.c`](../patch/bounce.c), is a small game past
the highest film speed; it paints into the buffer LVGL hands it and is otherwise on its own.) They are compiled once per model, with that model's address table (`models/<image>.h`) included in front.

## What changes in the image

The application leaves about 65 KB of erased flash behind it. The patch lives there, with two sizes of the
flash's own digits. Eight places in the stock code are bent to reach it:

| Place | Stock | Patched |
|---|---|---|
| the one call of the distance strip's drawer | draws the strip | asks us first; runs the stock drawer unless our screen is up |
| pointer to LVGL's encoder input | reads SET | runs the stock routine, then looks at what it read |
| two calls in the dial routine | one handler per direction | asks us first; runs the stock handler unless our screen is up |
| the start-up loader's call of the settings unpacker | unpacks the record | the same, then takes our bits out of the record |
| two calls of the settings packer | packs the record | the same, then adds our bits |
| the key scan's jump to what MENU does | Godox's panel, or a page back | the same, except in the game, where MENU leaves the game |

Then there are two `V` → `X` in the version texts, so Device Info tells a patched flash apart, and the MD5 in the trailer, which
the updater checks. `tools/build.py` proves after every build that nothing else differs.

## When it is there, and when it is not

Our screen is up only in **M**, on the main screen, with **no camera** on the shoe. In every other case each
entry point hands straight on to the stock code, and one drawing takes our widgets down.

On the screen there is one opaque box, the *paper*, over what the firmware drew. Everything else of ours lies on it. The
stock widgets keep living underneath, so there is nothing to restore. Three stock parts take touch (− , + and the
power slider) and are hidden while we are up.

## The arithmetic

Everything is counted in thirds of a stop, so the exposure equation is a sum:

    distance = guide number × √(film speed / 100) / √(power ratio) / f-number

    distance = level − 4 · (power + aperture)        in 24ths of a doubling of distance, from 1 m
    level    = 24·log2(guide number) + 4 · (film speed above ISO 100 − compensation)

The guide number is the firmware's own: 15 at ISO 100 in metres, 15.4 on the iT32 and iT32R. Power is thirds under full, aperture is thirds from
f/1. **One number, power + aperture, is the distance**; it is what the patch keeps while "the distance stays".
Compensation acts like a change of film speed: +1 asks for twice the light.

The sums are done in metres; feet are only shown. The stock firmware has a feet flag, but only a camera sets it, so the
patch has its own setting. Until that is used, the stock flag counts. The patch never writes it.

## Where its memory is

The firmware's RAM map ends exactly where its stack begins, 1 to 3 KB below the end of the chip's RAM. In all eight
images nothing refers to that gap but one word at `0x2001FFF0`. The patch's state, about 120 bytes, is at `0x2001FC00`.
Nobody clears them at start-up, so they are believed only when they carry the patch's mark.

The widgets are not listed anywhere: each one's `user_data` points to the next, starting at the stock value box. When
the firmware throws the screen away, they go with it.

## How settings survive power-off

The firmware keeps its settings in a record of 80 bytes, written by its own saver a moment after something
changed. Five bytes of that record (41 to 45) hold one flag each, and the loader masks them with 1 when it reads
them. That leaves seven bits in each that the firmware never looks at.

The patch puts its settings there after the stock packer has run, and takes them out after the stock unpacker has. It
contains no code that writes flash. A record written by a patched flash is a good record for the stock firmware too,
which cleans the spare bits the next time it saves. `test/emulate.py` checks all of this with Godox's own code.

## When the screen gives way

Our screen is up in M on the main screen, unless the firmware's camera flag says a camera is talking to the flash
(`0x2000051E` on the Fuji image; the flag and who sets it are in [FIRMWARE.md](FIRMWARE.md)). Then Godox's screen
is back, with what the camera reports.

A film camera with TTL contacts of its own, the Nikon FE2 for one, may make the flash set that flag although no
camera can tell it anything. The setting *On a TTL camera* covers this: with *Calculator* the patch ignores the flag.
It does not change the flag: Godox's code still sees the camera, as it would without the patch. The setting is the
lowest bit of the fifth spare byte.

## SET

A short press of SET acts when it is let go; a press held for 0.8 s opens our settings or closes them, and does nothing
else. In the game, SET fires at once. While Godox's lock is on (its flag is in `models/`, `A_LOCKED`), SET and the dial
are Godox's alone: holding SET for two seconds unlocks the flash, as without the patch.

## Touch

With Touch off, only swipes are read. With Touch on, the strips, the boxes and the table rows become clickable, and
one routine handles them: dragging moves a value one step for every column's width the finger travels, a tap on a
neighbour brings it to the middle, and a tap on the large number selects it. A vertical swipe cancels the tap that
LVGL would report when the finger lifts.

Godox's pull-down panel is a scrolling box, not a gesture. While our settings are up, its "scrollable" flag is off, so a
swipe down can close them.
