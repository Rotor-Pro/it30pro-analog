# Trying it on a flash

What has been seen on a real flash, and what has not:

| | Real flash | Emulator |
|---|---|---|
| iT30Pro F | yes, in M with nothing on the shoe | yes |
| iT30Pro C, N, S, L | reported working by their owners | yes |
| iT30Pro O | **never** | yes |
| iT30Pro F on a Fujifilm digital camera | yes: Godox's own screen comes back | the screen and dial only, with the camera flag set by hand |
| the other five iT30 Pro on a digital camera | **no report yet** | the same |
| iT32 with the Sony X5 | yes: in M, the wide panel, settings after power-off, the foot off and on again | yes |
| iT32 on a Sony digital camera | yes: Godox's own screens come back, in M too | the same |
| iT32 with another X5 foot | **no report yet** | each kind of foot, set by hand |
| iT32R | **never** | yes |
| On a TTL camera: *Calculator* | yes, on an iT32 with the Sony X5 on a Sony digital camera: the calculator stays in M, *Godox* brings Godox's screen back, TTL works as before | yes, on all eight, with the camera flag set by hand: the calculator stays up, *Godox* brings Godox's screen back, the setting survives power-off |
| Holding SET for the settings, and the lock | **not yet on a real flash** | yes, on all eight: a held SET opens and closes the settings and moves nothing else; with Godox's lock on, SET, a held SET and the dial leave the calculator alone |
| An iT32 with the Nikon X5 on a Nikon FE2 | reported: Godox's M screen instead of the calculator. The setting above is meant for this; not yet tried there | can not be simulated: the foot's messages are not modelled |

If you try one of the untested ones, please report what you find, with the model and firmware version.

The installer:

| | |
|---|---|
| The page's patcher | makes all eight images byte for byte as `tools/build.py` does (`test/installer.html`) |
| The page's sender | its packets are the ones `tools/flash.py` sends, checked for all eight images against a simulated flash |
| `tools/patch.py` | makes all eight images byte for byte as `tools/build.py` does, from Godox's archive or the `.bin` in it |
| `tools/flash.py` | has written an iT30Pro F, which worked afterwards |
| The page itself, from a browser to a real flash | Chrome on macOS has written an iT30Pro F and an iT32, which both worked afterwards. An owner has written an iT30Pro L with it: the page did not know that flash's answers and warned, and the flash worked |
| An interrupted transfer | **never tried** |
| The download that starts when you choose your flash | works in Chrome on macOS |
| Windows | **not yet tried**; Chrome and Edge need no driver for this kind of device |
| Linux | **not yet tried**; needs the rule in `tools/70-godox-update.rules`, which the page shows in step 5 |

## The light

On the iT30Pro F the power levels can be heard and seen to step as they did before the patch. Nobody has put a flash
meter in front of it yet. On the iT32 the distances were tried with a digital camera: they are right with the figures in
Godox's firmware (guide number 15.4), not with the 18 of the data sheet. The iT32R has the iT32's figures in its firmware,
although its head is another one; nobody has checked them. The patch sets the power with the same number the stock screen sets, and the light is made by
Godox's own code, so it should be what it was. Point 3 below is how to make sure.

## A short check after flashing

1. Menu → Device Info shows `X1.0x` instead of `V1.0x`.
2. M, nothing on the shoe: our screen. SET goes round, the dial changes what is selected.
3. Fire at 1/1, 1/8 and 1/64: the light changes by what the screen says. A flash meter, or a digital camera in manual
   with a plain sync cable, will do.
4. Swipe up: settings. Swipe down: back. On the main page, swipe down: Godox's panel.
5. Hold SET: the settings. Hold it again: back. Touch on: drag a strip, tap a neighbour. Touch off: taps do nothing.
6. Units: Feet. The distance is in ft, on both layouts.
7. On a TTL camera: *Calculator*, then put the flash on such a camera: the calculator stays. *Godox*: Godox's M screen.
8. Switch off and on: your settings and Godox's are still there.
9. TTL and Multi look and work as before.
10. With your camera on the shoe: TTL exposure, HSS, the distance strip, the camera's zoom and compensation.
11. Wireless, both as master and as receiver.
12. MENU opens and closes Godox's panel, as before.

If the flash does not start: hold MENU (iT30 Pro) or SET (iT32, iT32R) while you plug it in, and install the stock file (the installer page, `tools/flash.py` or G3). The bootloader
is not part of the update file, and the patch does not touch it.
