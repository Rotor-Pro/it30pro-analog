/* iT30ProC_V1.02: where the patch finds things. Made by tools/mkmodels.py; do not edit. */
/* stock image: MD5 f18ec37da9d2fe4dc3431b17256b9d37 */

/* routines */
#define LV_OBJ_CREATE                0x0803D060  /* LVGL v8, under its own names */
#define LV_LABEL_CREATE              0x0803ACB8
#define LV_LABEL_SET_TEXT            0x0803BA2C
#define LV_LABEL_SET_TEXT_FMT        0x0803BAA2
#define LV_OBJ_ALIGN                 0x0803C74E
#define LV_OBJ_SET_SIZE              0x08040920
#define LV_OBJ_ADD_FLAG              0x0803C616
#define LV_OBJ_CLEAR_FLAG            0x0803CF3E
#define LV_OBJ_ADD_EVENT_CB          0x0803C578
#define LV_OBJ_GET_CHILD             0x0803DA40
#define LV_OBJ_SET_LOCAL_STYLE_PROP  0x08040740
#define LV_OBJ_INVALIDATE_AREA       0x0803F250
#define LV_INDEV_GET_ACT             0x0803A384
#define LV_INDEV_GET_GESTURE_DIR     0x0803A390
#define LV_EVENT_GET_CODE            0x0803874C
#define LV_EVENT_GET_TARGET          0x080387C4
#define STOCK_DRAWER                 0x0800EB94  /* draws the distance band */
#define STOCK_READ                   0x0802C9F4  /* LVGL's encoder input: SET */
#define STOCK_UP                     0x08014FF0  /* the wheel, one direction */
#define STOCK_DOWN                   0x0800E33C  /* the wheel, the other */
#define STOCK_MENU                   0x08017598  /* what the MENU key does */
#define STOCK_UNPACK                 0x08031780  /* settings record -> variables */
#define STOCK_PACK                   0x0800E074  /* variables -> settings record */
#define STOCK_SAVE_SOON              0x0801DA20  /* "a setting changed" */
#define STOCK_SAVER                  0x0801DA30  /* writes a record to flash */
#define STOCK_TRIGGER                0x08016C70  /* decides when */
#define STOCK_LOADER                 0x0801921C  /* reads the newest record at start-up (only test/emulate.py uses it) */
#define STOCK_SCATTER                0x0800C190  /* sets up RAM at start-up (the same) */
#define STOCK_DELAY_MS               0x08028064  /* for test/boot.py: the two busy waits ... */
#define STOCK_DELAY_US               0x080280D8
#define STOCK_ERROR                  0x08010000  /* the error box */
#define STOCK_REFRESH                0x08047F68  /* ... and LVGL's refresh timer */

/* fonts */
#define FONT_20                      0x08055570  /* text, 20 px */
#define FONT_17                      0x080534C0  /* text, 17 px */
#define FONT_42                      0x0806B730  /* the big digits tools/mkfont.py scales down */

/* variables and widget handles */
#define A_CAMERA                     0x20000569  /* 1 = a camera is talking on the shoe */
#define A_FLASH_MODE                 0x2000057E  /* bits 0-1: 0 TTL, 1 M, 2 Multi */
#define A_POWER                      0x2000058A  /* tenths of a stop under full */
#define A_BAND_HOLD                  0x200005FE  /* 1 = the band is kept off */
#define A_GN_LOW                     0x200005FF  /* 1 = the wide panel is out: the lower guide number */
#define A_SCREEN_NO                  0x2000065B  /* 0 = the main screen without wireless */
#define A_FEET                       0x20000F21
#define A_SET_KEY                    0x20000A4C  /* SET as last read */
#define A_DIAL_GROUP                 0x20000A60  /* LVGL's focus group */
#define A_TICK                       0x20000B0C  /* LVGL's clock, ms */
#define A_LOCKED                     0x20000606  /* 1 = Godox's lock is on (the panel's lock tile); a held SET unlocks */
#define A_LOCKS                      0x2000007A  /* bit 1: the wheel is ignored, just after "turn the dial to unlock" */
#define A_MAIN_SCREEN                0x20000694  /* widget handles from here on */
#define A_VALUE_BOX                  0x200012E4
#define A_PW_SLIDER                  0x200012F8
#define A_BTN_PLUS                   0x20001320
#define A_BTN_MINUS                  0x20001328
#define A_PULL_DOWN                  0x20001228
#define A_PACKED                     0x20000C00  /* the packer's buffer */
#define A_ERROR                      0x200005EB  /* bits 0-3: the error number (test/boot.py) */
#define A_FINGER                     0x20000A54  /* LVGL's pointer device (test/boot.py) */
#define A_REFRESHED                  0x20000A90  /* LVGL's refresh state; the display is at +4 (test/boot.py) */

/* what the patch bends or owns */
#define SITE_BAND                    0x08045246
#define SITE_UP                      0x0800DFB2
#define SITE_DOWN                    0x0800DFBC
#define SITE_MENU                    0x08015984
#define SITE_UNPACK                  0x0801928C
#define SITE_PACK_SAVER              0x0801DA3A
#define SITE_PACK_TRIGGER            0x08016C94
#define SITE_READ_PTR                0x0804120C
#define IMAGE_END                    0x0809BD60
#define OWN_RAM                      0x2001FC00

/* what is not the same on all: the file, the guide number (24 x log2), the pins (port and bit), the unlock
   screen, the bytes to a glyph in LVGL's fonts, the model mark in front of the application (the iT32s restart on a wrong one) */
#define PAYLOAD_END                  0x000A8000
#define GN_OPEN                      0x0000005E
#define GN_WIDE                      0x00000053
#define PIN_WHEEL_A                  0x00000070
#define PIN_WHEEL_B                  0x00000071
#define PIN_SET                      0x0000002E
#define PIN_MENU                     0x0000002C
#define UNLOCK                       0x0000000B
#define FONT_GLYPH                   0x00000008
#define BOOT_MARK                    0xFFFFFFFF
#define PIN_POWER                    0x00000000
#define PORT_A                       0x00000040
