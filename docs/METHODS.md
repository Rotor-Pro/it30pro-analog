# How this was found out

Everything was done by reading the update file Godox publishes, and by trying things on two flashes, an iT30Pro F and later an iT32. No
protection was broken, because there is none: the file is plain machine code.

## 1. Reading the image

1. **The load address.** The file starts with a vector table, but nothing says where it runs. The first guess,
   `0x08000000`, was wrong and made every table look like noise. `0x0800C000` is proven by 135 function pointers in the
   image that only then hit function entries, and by the reset handler.
2. **Starting values of RAM.** They are packed (a small LZ scheme of the Arm linker). Unpacking them gave the tables:
   guide numbers, f-numbers.
3. **LVGL.** The strings are stripped, but how widgets are used gives the library away. With LVGL 8's
   public headers the structures can be read, and the routines named one by one.
4. **Who uses what.** Cross-references from the widget handles led to the strip's drawer, and from there to the
   calculator and the camera flag.

Tools: Ghidra with a short script that marks every function start, Capstone for scans, and GNU objdump.

## 2. Steps on the flash

Each build answered one question. The ones that went wrong taught the most.

| Build | Question | Outcome |
|---|---|---|
| 1–3 | does the strip draw if the inputs are given? | no; they also forced flags that other code reads. Rebuilt to lend the inputs only during the drawing |
| 4 | the same, done cleanly | yes |
| 5–6 | can SET and the dial change the aperture? | SET arrived, the dial did not: it bypasses LVGL on this screen |
| 7 | through the main loop's handlers? | yes |
| 10–12 | a screen of our own, in C | yes; 40 widgets are no problem |
| 13 | one opaque box over the stock screen instead of restyling its parts | simpler, and nothing to restore |
| 15 | what if a camera is connected? | reading the code showed that the cover would have stayed; fixed before anyone met it |
| 17 | can settings survive power-off without flash code of our own? | yes, inside the firmware's record |
| 19 | one source for six models | this repository |
| 20 | can the patch paint its own pixels, and fast enough? | yes: LVGL hands over its buffer, and only what moves is painted again |
| 21 | can the screen show a distance the flash cannot reach? | it could, with the distance held: the power ended at 1/1 and the number went on. A reader of the code found it. Now `test/host.c` turns the dial at random and compares the screen with the arithmetic |

## 3. From one model to eight

The six iT30 Pro images are builds of one source tree with the camera protocol exchanged. Code moves, RAM moves by a few dozen
bytes, but the instructions stay. [`tools/port.py`](../tools/port.py) uses that:

1. Disassemble both images and blank out everything that depends on an address.
2. Find runs of ten instructions that occur exactly once in each, and grow them while they stay equal. 96 to 98 % of
   the code lines up.
3. Let every lined-up instruction vote: the routine called here is the routine called there, and the variable loaded here is
   the variable loaded there.

[`tools/mkmodels.py`](../tools/mkmodels.py) then refuses anything ambiguous, and checks each result against the bytes: a
call has to reach its routine, the one pointer has to hold its address, the loader has to mask the five flag bytes, the
RAM above the stack has to be unused, and the flash behind the application has to be erased.

Two things did **not** carry over, and were changed for every model: the first versions kept their state in bytes of
Fuji's camera data, and their settings in record byte 79, which Sony uses.

The iT32 and the iT32R came later. The iT32 is a relative, not a build of the same source: 54 % of the code lines up, which
was still enough for most addresses. About a dozen were read by hand, and two things had changed under the same names: the
font records are larger, and the buttons sit on other pins. The iT32R was then carried over from the iT32.

## 4. Testing without the flashes

* **[`test/host.c`](../test/host.c)** runs the real `ui.c` on a computer with stand-ins for LVGL.
  [`tools/render.py`](../tools/render.py) draws the result with the fonts from the stock image.
* **[`test/monkey.py`](../test/monkey.py)** gives the stock firmware and the patched one the same random taps and turns and
  compares every picture outside our own screen.
* **[`test/emulate.py`](../test/emulate.py)** runs Godox's own loader, packer and saver in an ARM emulator, stock
  against patched, and compares RAM and flash byte for byte.
* **[`test/boot.py`](../test/boot.py)** boots the whole finished image, from reset to the main screen. It catches what
  the firmware sends to the display, and works SET, the dial and a finger. In TTL, in Multi, and in M with the camera flag
  set, every pixel has to be the same as in the stock firmware. Then it goes through our own screen, switches the flash
  off and on, and looks whether everything set is still set.

The emulated chip is simple: clocks are ready at once and transfers take no time. There is no hot-shoe MCU, so the
firmware's "Error 9" (it does not answer) is suppressed. What this cannot show is light: whether the flash fires with
the right power, TTL metering, the radio, timing at the shoe. Those need a real flash and a real camera.

## Another firmware version

1. Put the new image into `firmware/`, and add its name to `IMAGES` in `tools/mkmodels.py`.
2. Run `python3 tools/mkmodels.py`. It stops with a reason if anything is missing or ambiguous.
3. Run `python3 tools/build.py NAME`, then both emulator tests for that name.
4. Only then flash it.
