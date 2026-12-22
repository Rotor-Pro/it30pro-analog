# How a firmware file gets into the flash

Godox's updater, G3, is a small USB program. The installer page ([index.html](index.html), `installer/send.js`) and
`tools/flash.py` do what it does, so that nobody needs G3 to install this. This is what they send, how it was found
out, and what is still not known.

## Update mode

Switch the flash off, hold **MENU** (iT30 Pro) or **SET** (iT32, iT32R), and plug it into the computer. The bootloader then stays, shows "Upgrade" on the screen, and
shows up on USB as

| | |
|---|---|
| Vendor / product | `0483:572B`, "Godox", "Godox_IAP" |
| Kind | HID, vendor-defined usage page `0xFF00`, no report IDs |
| Reports | 64 bytes out, 64 bytes in |

This is Godox's own documented way, and it does not need the firmware behind the bootloader: it is the way back, too.
(Device Info in the flash's settings leads to the same mode while the cable is in.)

While Godox's updater is open it holds the device, and no other program finds it (seen on macOS).

## Frames

Commands and answers are 64-byte reports of one shape:

| Offset | Size | |
|---|---|---|
| 0 | 2 | `AA 55` |
| 2 | 1 | command |
| 3 | 57 | data |
| 60 | 4 | the sum of bytes 0..59 as a 32-bit number, big-endian |

There is no key, no encryption and no CRC: every check is a plain sum of bytes.

## A transfer

| | Computer sends | Flash answers |
|---|---|---|
| Who are you | frame `A0` | frame `A1`, data = its model as text, e.g. `iT30ProF` |
| Start | one report of 64 zero bytes, then after 10 ms or more frame `00` | frame `01` |
| Erase | frame `02` | frame `03`, about 2 s later |
| Each block | frame `08`: block number (32 bit, big-endian), sum of the block's 1024 bytes (the same), then the block as 16 reports of plain data | frame `05` |

Answers `01`, `03` and `05` carry the same text every time (`Godox_iap_Device`, `V1.0.0`, `V1.0.0`): the bootloader's
name and version.

What is sent is the file from its first byte up to the trailer: for the iT30 Pro `0xA8000` bytes, 672 blocks (iT32 and iT32R: `0xE1000`, 900 blocks), the main
firmware and the hot-shoe controller's firmware as one stream. The trailer (MD5, file name, end mark) never reaches
the flash. The computer checks it, and it compares the name in it with the model the flash reported; the flash itself
is never told which file it is getting.

After the last block nothing more is sent. There is no "finish" and no read-back. The flash stays in update mode
until it is unplugged and switched on.

The computer never sends an address, only block numbers counted from 0; where a block goes is the bootloader's
decision. `send.js` and `flash.py` refuse any file that is not `0xA8000` or `0xE1000` bytes of payload beginning with a vector table
for `0x0800C000`, so they cannot send a block number beyond the image (671, or 899).

Two details are copied from G3 because they cost nothing and assume nothing: the unused bytes of a block's `08` frame
hold bytes 971..1019 of the block before (G3 reuses one buffer), and the order and
pace are G3's. In one thing the page and `flash.py` are stricter: G3 takes any well-formed frame for a yes. They know
the answers above, stop before the erase if the first one is another, and do not say "done" if any later one is.
The flash cannot be read back, so its answers are all there is to go by.

## How this was found out

1. **Reading G3.** The macOS build of G3 V2.0 is a Qt program with its function names left in. Disassembling its
   update routine gave the device IDs, the frame layout, the order of the commands and the checks it makes on the
   file. That shows only the computer's half: G3 never looks at what an answer says.
2. **Asking the flash.** With an iT30Pro F in update mode, its USB description was read (it matches the report sizes
   above) and the single frame `A0` was sent. The answer was `iT30ProF`.
3. **Sending a whole image.** `tools/flash.py` wrote the patched image that was already on that flash, logging every
   answer: 672 blocks in 19.5 s, about 26 ms per block, every block answered `05`. The flash started and worked
   afterwards.
4. **The same from a browser.** The installer page, in Chrome on macOS, wrote that image again over WebHID. The
   flash started and worked afterwards.

## Not known

* What a refused block looks like. No transfer has failed yet, so every answer seen is a good one.
* What the bootloader does with a block number outside the image. Not something to try.
* What happens after an interrupted transfer. Godox's own instructions (hold MENU or SET, plug in) imply the bootloader
  survives it, and the update file does not contain the bootloader, but it has not been tried here.
* How the other models' bootloaders answer. An iT30Pro L answered every block with another code than `05`, and worked
  afterwards; which code has not been reported yet. An iT32 was written by the page and worked, and so was another iT32 that answered every block with 09. The page and
  `tools/flash.py` take 09 as a good answer since. Nothing is known for O and the iT32R. Their trailers follow the same
  naming, and G3 has one code path for all of them.
