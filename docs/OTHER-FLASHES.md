# Starting from here for another flash

This repository is about one family, the iT30 Pro, and its relatives iT32 and iT32R. If you would like to do something for another flash you own, this
page says which parts may help and which will not. Only those eight images have been looked at here; everything about
other flashes below is a reason to check, not a promise.

## What may carry over

| Part | Why | Where |
|---|---|---|
| The update protocol | Godox's updater has one code path for all the devices it serves, with one exception for older ones | [UPDATE-PROTOCOL.md](UPDATE-PROTOCOL.md), `tools/flash.py` |
| The file's trailer (MD5, name, end mark) | the updater checks it the same way for every device | [FIRMWARE.md](FIRMWARE.md#the-file) |
| The way in | reading the image, steps on the flash, testing without one | [METHODS.md](METHODS.md) |
| How the patch is built in | code behind the application, a few calls led to it, the stock code otherwise untouched, checked after every build | [HOW-IT-WORKS.md](HOW-IT-WORKS.md), `tools/build.py` |
| The emulator | if the chip is the same kind; the pins and the display will differ | `test/boot.py` |
| Carrying addresses from one build to another | between models built from the same source. Between the iT30 Pro and the iT32 it found most of them, the rest was read by hand | `tools/port.py` |

## What will not

* Every address in `models/`. They belong to exactly one file each.
* The screen: its size, its library, its fonts. Many flashes have a segment display and no graphics at all.
* The arithmetic's constants: guide numbers and power steps.
* The places that were free here: RAM above the stack, spare bits in the settings record, erased flash behind the application.

`tools/flash.py` and the installer page refuse anything that is not an image of these flashes. That is on purpose. Do not take
the check out to see what happens: write the size and start address of your device in, once you know them.

## An order that worked

1. **Have a way back first.** Keep the maker's file for your exact model. Find out how the device gets into update mode
   when its firmware does not start, and whether the bootloader is in the update file. If it is, stop and think.
2. **Read before writing.** Find where the image runs. Pointers to functions prove it, texts mislead (they did here).
3. **Put the maker's own file back once**, through the way you are going to use later. If that does not work, nothing else will.
4. **Change one harmless byte**, such as a letter of the version text, with a correct MD5. Now you know that a changed file is accepted.
5. **Then one question per build**, the smallest change that answers it. The table in [METHODS.md](METHODS.md#2-steps-on-the-flash) shows how that went here.
6. **Lend, do not force.** Give stock code the inputs it needs while it runs and put them back. Flags that other code reads are not yours.
7. **Compare with the stock firmware** in everything you did not mean to change: screens, settings, what is saved.
8. **Leave the light alone.** A flash tube and its capacitor are dangerous. Nothing here touches charging, firing, or
   the limits against overheating, and nothing built on it should.

## Being fair

Firmware belongs to its maker. Publish your own code and what you found out, never the maker's file or a patched copy
of it, and say plainly that the maker has nothing to do with it. If you build on this code, the [licence](../LICENSE.md)
goes with it: not for commercial use.

If you get somewhere, open an issue and tell. A link to your project is welcome here.
