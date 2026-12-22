/* iT30ProN_V1.02: where the patch finds things. Made by tools/mkmodels.py; do not edit. */
/* stock image: MD5 eddf47c2294b5cb00e3f3f53aaca42cf */

/* routines */
#define LV_OBJ_CREATE                0x0803C5E8  /* LVGL v8, under its own names */
#define LV_LABEL_CREATE              0x0803A240
#define LV_LABEL_SET_TEXT            0x0803AFB4
#define LV_LABEL_SET_TEXT_FMT        0x0803B02A
#define LV_OBJ_ALIGN                 0x0803BCD6
#define LV_OBJ_SET_SIZE              0x0803FEA8
#define LV_OBJ_ADD_FLAG              0x0803BB9E
#define LV_OBJ_CLEAR_FLAG            0x0803C4C6
#define LV_OBJ_ADD_EVENT_CB          0x0803BB00
#define LV_OBJ_GET_CHILD             0x0803CFC8
#define LV_OBJ_SET_LOCAL_STYLE_PROP  0x0803FCC8
#define LV_OBJ_INVALIDATE_AREA       0x0803E7D8
#define LV_INDEV_GET_ACT             0x0803990C
#define LV_INDEV_GET_GESTURE_DIR     0x08039918
#define LV_EVENT_GET_CODE            0x08037CD4
#define LV_EVENT_GET_TARGET          0x08037D4C
#define STOCK_DRAWER                 0x0800E68C  /* draws the distance band */
#define STOCK_READ                   0x0802BF7C  /* LVGL's encoder input: SET */
#define STOCK_UP                     0x08014800  /* the wheel, one direction */
#define STOCK_DOWN                   0x0800DE78  /* the wheel, the other */
#define STOCK_MENU                   0x08016D18  /* what the MENU key does */
#define STOCK_UNPACK                 0x08030D08  /* settings record -> variables */
#define STOCK_PACK                   0x0800DBB0  /* variables -> settings record */
#define STOCK_SAVE_SOON              0x0801CF54  /* "a setting changed" */
#define STOCK_SAVER                  0x0801CF64  /* writes a record to flash */
#define STOCK_TRIGGER                0x08016448  /* decides when */
#define STOCK_LOADER                 0x08018C60  /* reads the newest record at start-up (only test/emulate.py uses it) */
#define STOCK_SCATTER                0x0800C190  /* sets up RAM at start-up (the same) */
#define STOCK_DELAY_MS               0x080275E0  /* for test/boot.py: the two busy waits ... */
#define STOCK_DELAY_US               0x08027654
#define STOCK_ERROR                  0x0800FB1C  /* the error box */
#define STOCK_REFRESH                0x080474E8  /* ... and LVGL's refresh timer */

/* fonts */
#define FONT_20                      0x08054784  /* text, 20 px */
#define FONT_17                      0x080526D4  /* text, 17 px */
#define FONT_42                      0x0806A944  /* the big digits tools/mkfont.py scales down */

/* variables and widget handles */
#define A_CAMERA                     0x20000526  /* 1 = a camera is talking on the shoe */
#define A_FLASH_MODE                 0x2000053A  /* bits 0-1: 0 TTL, 1 M, 2 Multi */
#define A_POWER                      0x20000546  /* tenths of a stop under full */
#define A_BAND_HOLD                  0x200005B8  /* 1 = the band is kept off */
#define A_GN_LOW                     0x200005B9  /* 1 = the wide panel is out: the lower guide number */
#define A_SCREEN_NO                  0x2000061B  /* 0 = the main screen without wireless */
#define A_FEET                       0x20000EE1
#define A_SET_KEY                    0x20000A0C  /* SET as last read */
#define A_DIAL_GROUP                 0x20000A20  /* LVGL's focus group */
#define A_TICK                       0x20000ACC  /* LVGL's clock, ms */
#define A_LOCKED                     0x200005C0  /* 1 = Godox's lock is on (the panel's lock tile); a held SET unlocks */
#define A_LOCKS                      0x2000007A  /* bit 1: the wheel is ignored, just after "turn the dial to unlock" */
#define A_MAIN_SCREEN                0x20000654  /* widget handles from here on */
#define A_VALUE_BOX                  0x200012A4
#define A_PW_SLIDER                  0x200012B8
#define A_BTN_PLUS                   0x200012E0
#define A_BTN_MINUS                  0x200012E8
#define A_PULL_DOWN                  0x200011E8
#define A_PACKED                     0x20000BC0  /* the packer's buffer */
#define A_ERROR                      0x200005A5  /* bits 0-3: the error number (test/boot.py) */
#define A_FINGER                     0x20000A14  /* LVGL's pointer device (test/boot.py) */
#define A_REFRESHED                  0x20000A50  /* LVGL's refresh state; the display is at +4 (test/boot.py) */

/* what the patch bends or owns */
#define SITE_BAND                    0x080447CE
#define SITE_UP                      0x0800DAEE
#define SITE_DOWN                    0x0800DAF8
#define SITE_MENU                    0x0801517C
#define SITE_UNPACK                  0x08018CD0
#define SITE_PACK_SAVER              0x0801CF6E
#define SITE_PACK_TRIGGER            0x0801646C
#define SITE_READ_PTR                0x08040794
#define IMAGE_END                    0x0809AF70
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
