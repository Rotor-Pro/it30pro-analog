/* iT30ProF_V1.02: where the patch finds things. Made by tools/mkmodels.py; do not edit. */
/* stock image: MD5 d9abeb01e27dc047526989913658f4bd */

/* routines */
#define LV_OBJ_CREATE                0x0803CE18  /* LVGL v8, under its own names */
#define LV_LABEL_CREATE              0x0803AA70
#define LV_LABEL_SET_TEXT            0x0803B7E4
#define LV_LABEL_SET_TEXT_FMT        0x0803B85A
#define LV_OBJ_ALIGN                 0x0803C506
#define LV_OBJ_SET_SIZE              0x080406D8
#define LV_OBJ_ADD_FLAG              0x0803C3CE
#define LV_OBJ_CLEAR_FLAG            0x0803CCF6
#define LV_OBJ_ADD_EVENT_CB          0x0803C330
#define LV_OBJ_GET_CHILD             0x0803D7F8
#define LV_OBJ_SET_LOCAL_STYLE_PROP  0x080404F8
#define LV_OBJ_INVALIDATE_AREA       0x0803F008
#define LV_INDEV_GET_ACT             0x0803A13C
#define LV_INDEV_GET_GESTURE_DIR     0x0803A148
#define LV_EVENT_GET_CODE            0x08038504
#define LV_EVENT_GET_TARGET          0x0803857C
#define STOCK_DRAWER                 0x0800E9E0  /* draws the distance band */
#define STOCK_READ                   0x0802C7AC  /* LVGL's encoder input: SET */
#define STOCK_UP                     0x0801534C  /* the wheel, one direction */
#define STOCK_DOWN                   0x0800E1D4  /* the wheel, the other */
#define STOCK_MENU                   0x080178AC  /* what the MENU key does */
#define STOCK_UNPACK                 0x08031540  /* settings record -> variables */
#define STOCK_PACK                   0x0800DF14  /* variables -> settings record */
#define STOCK_SAVE_SOON              0x0801D90C  /* "a setting changed" */
#define STOCK_SAVER                  0x0801D91C  /* writes a record to flash */
#define STOCK_TRIGGER                0x08016FDC  /* decides when */
#define STOCK_LOADER                 0x08019504  /* reads the newest record at start-up (only test/emulate.py uses it) */
#define STOCK_SCATTER                0x0800C190  /* sets up RAM at start-up (the same) */
#define STOCK_DELAY_MS               0x08027E10  /* for test/boot.py: the two busy waits ... */
#define STOCK_DELAY_US               0x08027E84
#define STOCK_ERROR                  0x0800FE88  /* the error box */
#define STOCK_REFRESH                0x08047D4C  /* ... and LVGL's refresh timer */

/* fonts */
#define FONT_20                      0x08055090  /* text, 20 px */
#define FONT_17                      0x08052FE0  /* text, 17 px */
#define FONT_42                      0x0806B250  /* the big digits tools/mkfont.py scales down */

/* variables and widget handles */
#define A_CAMERA                     0x2000051E  /* 1 = a camera is talking on the shoe */
#define A_FLASH_MODE                 0x20000532  /* bits 0-1: 0 TTL, 1 M, 2 Multi */
#define A_POWER                      0x2000053E  /* tenths of a stop under full */
#define A_BAND_HOLD                  0x200005B2  /* 1 = the band is kept off */
#define A_GN_LOW                     0x200005B3  /* 1 = the wide panel is out: the lower guide number */
#define A_SCREEN_NO                  0x2000060F  /* 0 = the main screen without wireless */
#define A_FEET                       0x20000ED5
#define A_SET_KEY                    0x20000A00  /* SET as last read */
#define A_DIAL_GROUP                 0x20000A14  /* LVGL's focus group */
#define A_TICK                       0x20000AC0  /* LVGL's clock, ms */
#define A_LOCKED                     0x200005BA  /* 1 = Godox's lock is on (the panel's lock tile); a held SET unlocks */
#define A_LOCKS                      0x2000007A  /* bit 1: the wheel is ignored, just after "turn the dial to unlock" */
#define A_MAIN_SCREEN                0x20000648  /* widget handles from here on */
#define A_VALUE_BOX                  0x20001298
#define A_PW_SLIDER                  0x200012AC
#define A_BTN_PLUS                   0x200012D4
#define A_BTN_MINUS                  0x200012DC
#define A_PULL_DOWN                  0x200011DC
#define A_PACKED                     0x20000BB4  /* the packer's buffer */
#define A_ERROR                      0x2000059F  /* bits 0-3: the error number (test/boot.py) */
#define A_FINGER                     0x20000A08  /* LVGL's pointer device (test/boot.py) */
#define A_REFRESHED                  0x20000A44  /* LVGL's refresh state; the display is at +4 (test/boot.py) */

/* what the patch bends or owns */
#define SITE_BAND                    0x08045014
#define SITE_UP                      0x0800DE62
#define SITE_DOWN                    0x0800DE6C
#define SITE_MENU                    0x08015CC8
#define SITE_UNPACK                  0x08019574
#define SITE_PACK_SAVER              0x0801D926
#define SITE_PACK_TRIGGER            0x08017000
#define SITE_READ_PTR                0x08040FC4
#define IMAGE_END                    0x0809B888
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
