# What is in the firmware

Addresses here are for the Fujifilm image, V1.02, unless a table says otherwise. The same things in the other five
images are in [`models/`](../models).

## The file

| Offset | What |
|---|---|
| `0x00000` | the main MCU's application, plain Cortex-M4 code, linked to run at `0x0800C000` |
| `0x8F888` | erased up to `0xA0000` |
| `0xA0000` | a second firmware, for the small MCU that talks to the hot shoe |
| `0xA8000` | trailer: MD5 of everything before it, the file name, its length, `AA 55 66 99 77 88 22 33` |

There is no encryption and no signature. The trailer guards against a broken download. Godox's G3 updater takes a
repacked image with a correct MD5, also when the version number is the one already on the flash.

| Image | Application ends | Stack top | Instructions that line up with the Fuji image |
|---|---|---|---|
| C V1.02 | `0x0809BD60` | `0x2001F478` | 95.8 % |
| N V1.02 | `0x0809AF70` | `0x2001F3F0` | 97.5 % |
| S V1.07 | `0x0809BA3C` | `0x2001F478` | 97.1 % |
| F V1.02 | `0x0809B888` | `0x2001F3E8` | 100 % |
| O V1.01 | `0x0809B53C` | `0x2001F430` | 98.0 % |
| L V1.01 | `0x0809B540` | `0x2001F438` | 97.1 % |

The Sony file names itself `iT30ProSiT30SV480S_V1.07.bin` in its trailer, so it probably serves other models too.

## The chip

Register use matches an STM32F405/407: flash controller at `0x40023C00` with 16 KB sectors, GPIO ports A to H, 128 KB of
RAM plus 64 KB of core-coupled RAM, which the start-up code clears. The code uses ST's HAL.

| Flash | What |
|---|---|
| `0x08000000` | bootloader; not in the update file, so a bad application can be replaced |
| `0x08008000` | sector 2; holds the settings records at `0x0800B800` |
| `0x0800C000` | the application |

Inputs found while making the emulator work: SET is C14 (low = pressed), the dial's two contacts are H0 and H1, A6 is
high without USB power, and the battery and temperatures come through ADC1 with DMA2 stream 0.

## The user interface is LVGL 8

All symbols are stripped, but structure sizes, event numbers and style numbers are those of LVGL 8.x. The display is
320 × 172, RGB565. Event codes used here: 1 pressed, 2 pressing, 4 short clicked, 12 gesture. Gesture directions: 1
left, 2 right, 4 up, 8 down.

| Font | Size | Characters |
|---|---|---|
| `0x0806B250` | 42 px, bold | space `.` `0`–`9` `F L O T` |
| `0x08055090` | 20 px | `%` `+` `-` `.` `/` digits `:` `A`–`Z` `a`–`z` |
| `0x08052FE0` | 17 px | the same |
| `0x0805123C` | 9 px | digits and `.` |

Nothing lies between 22 and 42 px for digits. `tools/mkfont.py` scales the 42 px digits to 24 and 32 px at build time.

| Screen number (`0x2000060F`) | What |
|---|---|
| 0, 1, 2 | the main screen: wireless off, and two wireless modes |
| 3 | the menu |
| 9 | battery empty |
| 10 | charging |
| 11 | "slide right or turn the dial to unlock" |

For a moment after unlocking by dial, bit 1 of `0x2000007A` makes the dial handlers ignore further clicks.

The top bar is eleven labels, `0x200006A4` to `0x200006CC`, and reaches down to y 26. The pull-down panel is a
box at `0x200011DC` that scrolls, with the panel above and a clear spacer over the main screen.

## The distance strip that started this

On the main screen there is a strip with a scale from 0.5 to 9 m. With a camera on the shoe it shows how far the light
reaches. The calculator (file `0x3BA38`) and its tables have everything needed for M: guide number per third of a
stop, f-numbers, film speeds. But aperture and film speed come from the camera, and the drawer returns at once when
the camera flag `0x2000051E` is 0. So on a film camera the strip stays empty.

| RAM | What |
|---|---|
| `0x2000051E` | 1 = a camera is talking |
| `0x20000532` | bits 0–1: 0 TTL, 1 M, 2 Multi |
| `0x2000053E` | power in tenths of a stop under full, 0 to 70; thirds are 3 and 7 |
| `0x200005B3` | which guide number table: 0 = GN 15, else GN 11, with the `W` symbol in the top bar (the wide panel) |
| `0x20000ED5` | feet instead of metres; set by a camera, no menu for it was found |

## Two ways for the dial

On most screens the dial reaches LVGL as an encoder. On the main screen it does not: the main loop's routine
`0x0800DD94` takes the clicks first and calls one handler per direction (`0x0801534C`, `0x0800E1D4`). Only SET comes
through LVGL's encoder input (`0x0802C7AC`). Missing that cost two builds.

## How settings are kept

| Address | What |
|---|---|
| `0x08019504` | loader: newest of 25 slots of 80 bytes at `0x0800B800` whose first byte is `Z` |
| `0x08031540` | unpacker: record → variables |
| `0x0800DF14` | packer: variables → record |
| `0x08016FDC` | trigger: counts down, packs, compares with the last record, saves if they differ |
| `0x0801D91C` | saver: programs 20 words; sector 2 is erased when the slots run out |
| `0x0801D90C` | "a setting changed": starts the countdown |

The packer fills 79 bytes, and byte 79 is free, on every model but Sony, which uses all 80. Bytes 41 to 45 are
five one-bit flags that the loader masks with 1 on every model. That is where the patch keeps its own settings.
