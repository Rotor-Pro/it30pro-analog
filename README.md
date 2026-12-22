# it30pro-analog

An exposure and distance calculator for the M mode of the **Godox iT30 Pro** and **iT32** flashes, made for film cameras. The flash
shows power, aperture and distance together, for the film speed you set. Set two of them and it gives you the third,
so you can read the exact settings off the flash instead of working them out from a guide number.

<img src="docs/img/on-a-film-camera.jpg" width="560" alt="An iT32 on a film camera. Its screen shows power 1/64, aperture f/1.4 and distance 1.9 m, each on its own slider.">

*An iT32 on a film camera: at 1/64 and f/1.4 the light is right at 1.9 m.*

The two layouts, the settings page and the light screen:

![The two layouts, the settings page and the light screen](docs/img/overview.png)

The stock flash has a distance scale, but it stays empty without a camera that reports aperture and film speed. This
patch lets you enter them on the flash.

## When it is active

Only in M, and only when no camera is talking to the flash. Everywhere else the flash is as Godox made it.

| | What the flash shows |
|---|---|
| **M**, on a film camera, on a plain hot shoe or cable, or in your hand | the calculator |
| **M**, on a camera the flash communicates with (the system it was made for) | Godox's own M screen |
| **M**, on a film camera that the flash takes for a digital one (see below) | Godox's own M screen, or the calculator if you choose |
| **TTL** and **Multi**, on anything | Godox's own screens |

The flash decides this by whether a camera answers on the data contacts of the shoe, the ones TTL runs over. A film
camera only closes the centre contact to fire, so the calculator stays. Put the flash on its own digital body and
Godox's M screen is back by itself, with the aperture and film speed the camera reports; take it off and the
calculator returns.

The iT32 sits on a separate foot, the X5. The calculator shows with the foot attached, whichever camera system it is for.
Take the foot off and Godox's screen is back until you put it on again.

### Film cameras with TTL contacts

Some film cameras did TTL flash in their own way and have extra contacts in the shoe, the Nikon FE2 for one. Where
those contacts meet the flash's own, the flash may take the camera for a digital one and show Godox's M screen. It
cannot do TTL with such a camera either: Godox's flashes speak the digital protocol only.

For these there is a setting, **On a TTL camera**: *Calculator* keeps the calculator up in M although the flash thinks a
camera is talking. Set it with the flash in your hand, then put it on the camera. It comes as *Godox*, and it should be
*Godox* again before you use the flash on a digital camera, where the camera may also set the flash's power.

The patch is a layer on top of Godox's firmware. It adds its own code behind Godox's, leads eight places in Godox's
code to it, and marks the version text with an X. Everything else, the light output and TTL included, is Godox's
own code, byte for byte. Installing Godox's file again removes it.

Both have been seen on real flashes: the calculator, and the step back to Godox's screen when an iT30Pro F goes onto
a Fujifilm camera, or an iT32 onto a Sony one. See [docs/TESTING.md](docs/TESTING.md).

> **This is an unofficial modification, made without Godox.** It may void your warranty. You flash it at your own risk.
> The Fujifilm iT30 Pro is the one this was made on, and an iT32 with the Sony X5 has been tried the same way. Owners have
> reported the Canon, Nikon, Sony and Leica iT30 Pro working on their flashes; Olympus / Panasonic and the **iT32R have been
> tested in an emulator only**. See
> [docs/TESTING.md](docs/TESTING.md).

## Installing it

**[Open the installer](https://rotor-pro.github.io/it30pro-analog/)** in Chrome or Edge on a computer. It walks you
through six steps: pick your flash, which starts the download of Godox's firmware from godox.com; give the page
that file; it adds the screen and writes the result to the flash over USB. Nothing is uploaded; the page works on your own computer. Safari, Firefox
and phones cannot reach USB devices; there the page says so and asks you to switch. If you would rather use Godox's
updater, the page can save the patched file instead of writing it.

The same page puts Godox's original back.

### From a terminal

No browser and no compiler, only Python 3. Download Godox's archive for your flash ([links](firmware/README.md)), then:

```bash
git clone https://github.com/Rotor-Pro/it30pro-analog && cd it30pro-analog
python3 tools/patch.py ~/Downloads/Godox_Firmware_iT30ProF_V1.02.zip
```

That writes `iT30ProF_V1.02_analog_v26.bin`, and only if it is byte for byte the build that was tested. To write it to
the flash, switch the flash off, hold **MENU** (iT30 Pro) or **SET** (iT32, iT32R) while you plug it into the computer (its
screen should say "Upgrade"), and run:

```bash
python3 -m venv venv && venv/bin/pip install hidapi
venv/bin/python tools/flash.py iT30ProF_V1.02_analog_v26.bin --send
```

`flash.py` writes Godox's own `.bin` back the same way. To compile the patch yourself instead, see
[Building it yourself](#building-it-yourself).

### Linux

Linux lets only root open USB devices like this one, so neither the browser nor `flash.py` can open the flash. Allow it
once; the installer shows the same in step 5:

```bash
sudo cp tools/70-godox-update.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
```

The rule covers only the flash in update mode and whoever is logged in at the computer. Delete the file to undo it.
Use Chrome or Edge from a `.deb` or `.rpm` package: Snap and Flatpak versions may block USB devices all the same.

## Using it

| | |
|---|---|
| **SET** | moves the selection: power → aperture → distance → aperture → power |
| **Dial** | changes what is selected |
| **The answer** | is the number that moves by itself. On the aperture, the number SET came from stays as it is |
| **Shaded** | what negative film still takes: one stop under to three over |
| **Swipe up** | settings. Swipe down, or up again, to go back |
| **Swipe down** on the main page | Godox's own panel, as always |

| Setting | |
|---|---|
| ISO | film speed, 25 to 6400, and [one more thing](#one-more-thing) |
| Steps | the dial moves by whole stops or by thirds |
| Comp. | flash compensation, ±3 stops. +1 gives the film one stop more light |
| Layout | *Sliders*: three strips on the whole screen, as it comes. *Table*: the three numbers and five apertures at a glance |
| Screen | dark, or light for the sun |
| Touch | *On*: drag the strips and tap the numbers. *Off*: only swipes count |
| Units | distances in meters or feet |
| On a TTL camera | *Godox*, as it comes: when a camera talks to the flash, Godox's screen. *Calculator*: the calculator stays. For [film cameras with TTL contacts](#film-cameras-with-ttl-contacts) |

All of them survive power-off, and so does the aperture.

With the wide-angle panel out (the `W` symbol) the light does not reach as far. The distances take that into account.
They follow the figures in Godox's own firmware: guide number 15 for the iT30 Pro and 15.4 for the iT32, whose data sheet
says 18. Tried with a digital camera, 15.4 is right.

### One more thing

There is a small game on the flash, for the evening when the light is gone. It waits one click past ISO 6400 in the
settings. In *Bounce* you tilt a little flash with the dial and light somebody across the room with exactly as many
bounces off ceiling and floor as they ask for. SET starts it and fires, MENU leaves it at any point.

What it does and does not do, for anyone checking the code:

* It is all in `patch/bounce.c`, with its pictures in `patch/bounce_art.h`, about 17 KB of the patch.
* It only draws on the screen and reads the dial and SET. It never fires the flash and does not touch the power, the
  aperture or the film speed; when you leave, they are what they were.
* It keeps one thing: your best score, in the same spare bits of the settings record as the patch's other settings.
* It does not run unless you start it, and it ends by itself when a camera talks to the flash.

## Models

| Flash | Firmware | Real flash | Emulator |
|---|---|---|---|
| iT30Pro F (Fujifilm) | V1.02 | ✓ | ✓ |
| iT30Pro C (Canon) | V1.02 | ✓ reported by an owner | ✓ |
| iT30Pro N (Nikon) | V1.02 | ✓ reported by an owner | ✓ |
| iT30Pro S (Sony) | V1.07 | ✓ reported by an owner | ✓ |
| iT30Pro O (Olympus / Panasonic) | V1.01 | – | ✓ |
| iT30Pro L (Leica) | V1.01 | ✓ reported by an owner | ✓ |
| iT32, with any X5 foot | V1.18 | ✓ with the Sony X5 | ✓ |
| iT32R (round head), with any X5 foot | V1.02 | – **untested** | ✓ |

The shoe does not matter for a film camera, but the firmware does: use the one for the flash you have. The iT32 and the
iT32R are two flashes; each starts only with its own firmware.

**The iT32R is untested so far.** It has run in an emulator, never on the flash. Its distances are unproven as well: Godox's
firmware gives the round head the same figures as the iT32. If you have one, try the light with a digital camera
first, and please [tell us](https://github.com/Rotor-Pro/it30pro-analog/issues) how it went.

One exception to "the shoe does not matter": the Sony versions of the iT30 Pro and of the X5 have Sony's foot, which is longer at the front because
of its row of data pins. It may not go into the plain shoe of many film cameras. If you are buying a flash for a
film camera, one of the other versions is the safer choice.

## Building it yourself

There are no firmware files here, neither Godox's nor patched ones. The installer page carries the compiled patch
(`docs/installer/patches.js`) and applies it to your own download. To build that patch, or a whole image, from source:

1. You need Python 3, `clang`, and the GNU Arm tools (`arm-none-eabi-ld`, from a package named like
   `arm-none-eabi-binutils`). If they go by another name, set `ARM_PREFIX`.
2. Put Godox's stock file into `firmware/` ([where to get it](firmware/README.md)).
3. Run:

   ```bash
   python3 tools/build.py
   ```

   It builds `out/<name>_analog_v26.bin` for every stock file it finds, and checks each one. Another version of
   clang may give other bytes than the tested build; `tools/patch.py` always gives that one. The tested build was
   made with Apple clang 17.0.0 (clang-1700.6.4.2) and GNU ld 2.24.90 (from Android NDK r10e); with these the bytes
   should come out the same. `--fnumber` and
   `--iso` choose what the flash starts with (f/8 and ISO 400 otherwise).
4. Write it to the flash: `python3 tools/flash.py out/<name>_analog_v26.bin --send` (needs `pip install hidapi`), or
   with Godox's G3 updater. Device Info then shows, for example, `X1.02` instead of `V1.02`.

`python3 tools/mkweb.py --check` says whether the patch the page carries is what this source builds.

The MD5 that the page and `patch.py` compare with comes from this repository too. It shows that the file came out as it
was built here. It cannot show that you may trust what was built here: for that, read `patch/` and build it yourself.

**Going back:** install the stock file the same way. That also works when the flash does not start any more. The bootloader is not part of the update.

## How it works, and how it was found out

* [How the patch works](docs/HOW-IT-WORKS.md): what it bends, where it lives, the arithmetic, how settings are kept
* [What is in the firmware](docs/FIRMWARE.md): the map of the image, the screens, the fonts, the settings record
* [How this was found out](docs/METHODS.md): the steps, the mistakes, and how one model became eight
* [How a firmware file gets into the flash](docs/UPDATE-PROTOCOL.md): the updater's USB protocol
* [Trying it on a flash](docs/TESTING.md): what has been tested where, and a checklist
* [Starting from here for another flash](docs/OTHER-FLASHES.md): what may carry over, and what will not

```
patch/     the patch itself: ui.c, entry.S, the linker script
models/    one address table per firmware, made by tools/mkmodels.py
docs/      index.html    the installer page, with installer/patch.js (adds the screen to a stock file in the
                         browser) and installer/send.js (writes it to the flash)
tools/     build.py      stock image + patch -> patched image, and the check of it
           patch.py      the same from the compiled patch, without a compiler
           mkweb.py      writes the compiled patch the installer page carries
           flash.py      writes an image to the flash from a terminal
           70-godox-update.rules  lets Linux users open the flash in update mode
           stamp.py      marks the page's files with their contents, so browsers never mix old and new
           mkfont.py     scales the flash's big digits to the two sizes the screen needs
           port.py       carries addresses from one firmware to another by matching code
           mkmodels.py   uses it to write models/, and checks every address
           render.py     draws the screens on a computer
test/      host.c        the patch's logic, run on a computer (with host_test.h; walk.txt is a script for it)
           emulate.py    Godox's settings code, stock against patched
           boot.py       the whole flash, booted and operated in an emulator
           monkey.py     the same random taps and turns on the stock firmware and on the patched one, compared
           bounce.py     the game on its own: whole games played, and everything painted compared
           installer.html  the installer's patcher and sender, checked in a browser
```

The tests need `pip install -r requirements.txt` and the stock images:

```bash
python3 test/emulate.py && python3 test/boot.py && python3 test/bounce.py
```

For the installer, serve the folder (`python3 -m http.server`) and open `test/installer.html` through it.

## Licence

The code and texts here are under the [PolyForm Noncommercial License 1.0.0](LICENSE.md). You may use them, change
them and pass them on for anything that is not commercial: your own flash, a hobby project, study, research, a
non-profit. **Selling this, or charging for installing it, is not allowed without permission.** To ask for that, open an
issue.

Godox's firmware is Godox's, and none of it is
included. The digits on the screen are scaled from the stock image you provide, at build time or in the installer page. The pictures in `docs/img` show the
patch's screens, with Godox's own top bar above them. Godox, iT30 and iT32 are names of GODOX Photo
Equipment Co., Ltd., which has nothing to do with this project.
