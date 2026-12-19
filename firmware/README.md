# Put Godox's firmware here

This repository holds none of it. Download the archive for your flash from Godox's
product page ([iT30Pro](https://www.godox.com/product-e/iT30Pro.html), [iT32](https://www.godox.com/product-e/iT32-X5.html),
[iT32R](https://www.godox.com/product-e/iT32R.html)), unpack it, and put the `.bin` into this
folder under its own name. `tools/build.py` takes exactly these files (it compares the MD5):

| Flash | File | MD5 |
|---|---|---|
| iT30Pro C (Canon) | `iT30ProC_V1.02.bin` | `f18ec37da9d2fe4dc3431b17256b9d37` |
| iT30Pro N (Nikon) | `iT30ProN_V1.02.bin` | `eddf47c2294b5cb00e3f3f53aaca42cf` |
| iT30Pro S (Sony) | `iT30ProS_V1.07.bin` | `e754e454beb422ddeb05d50e2544d4af` |
| iT30Pro F (Fujifilm) | `iT30ProF_V1.02.bin` | `d9abeb01e27dc047526989913658f4bd` |
| iT30Pro O (Olympus / Panasonic) | `iT30ProO_V1.01.bin` | `bd5db062a5dcfa51231012f1a7342b2f` |
| iT30Pro L (Leica) | `iT30ProL_V1.01.bin` | `0141cb729796a76ea624df3811ebfba8` |
| iT32 | `iT32_V1.18.bin` | `d0689bf9968972dd847922de628abbe7` |
| iT32R | `iT32R_V1.02.bin` | `fa798195ea6c985f610206f97bd5406b` |

The iT32's archive holds a second file for a special edition of the flash. The patch is not made for that one.

A newer version from Godox needs a new address table first: see "Another firmware version" in
[docs/METHODS.md](../docs/METHODS.md).

Keep the stock file. Flashing it again is the way back.
