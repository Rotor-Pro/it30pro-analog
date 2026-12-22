/* iT32R_V1.02: where the patch finds things. Made by tools/mkmodels.py; do not edit. */
/* stock image: MD5 fa798195ea6c985f610206f97bd5406b */

/* routines */
#define LV_OBJ_CREATE                0x0804C168  /* LVGL v8, under its own names */
#define LV_LABEL_CREATE              0x08049D8C
#define LV_LABEL_SET_TEXT            0x0804AB14
#define LV_LABEL_SET_TEXT_FMT        0x0804AB92
#define LV_OBJ_ALIGN                 0x0804B852
#define LV_OBJ_SET_SIZE              0x0804FA68
#define LV_OBJ_ADD_FLAG              0x0804B71A
#define LV_OBJ_CLEAR_FLAG            0x0804C046
#define LV_OBJ_ADD_EVENT_CB          0x0804B678
#define LV_OBJ_GET_CHILD             0x0804CB48
#define LV_OBJ_SET_LOCAL_STYLE_PROP  0x0804F888
#define LV_OBJ_INVALIDATE_AREA       0x0804E394
#define LV_INDEV_GET_ACT             0x08049454
#define LV_INDEV_GET_GESTURE_DIR     0x08049460
#define LV_EVENT_GET_CODE            0x080477DC
#define LV_EVENT_GET_TARGET          0x08047854
#define STOCK_DRAWER                 0x080153D0  /* draws the distance band */
#define STOCK_READ                   0x0803B628  /* LVGL's encoder input: SET */
#define STOCK_UP                     0x0801D7F4  /* the wheel, one direction */
#define STOCK_DOWN                   0x080148A8  /* the wheel, the other */
#define STOCK_MENU                   0x08020A18  /* what the MENU key does */
#define STOCK_UNPACK                 0x08040744  /* settings record -> variables */
#define STOCK_PACK                   0x080145D0  /* variables -> settings record */
#define STOCK_SAVE_SOON              0x0802A180  /* "a setting changed" */
#define STOCK_SAVER                  0x0802A1B0  /* writes a record to flash */
#define STOCK_TRIGGER                0x0801FEDC  /* decides when */
#define STOCK_LOADER                 0x080239C4  /* reads the newest record at start-up (only test/emulate.py uses it) */
#define STOCK_SCATTER                0x0800C190  /* sets up RAM at start-up (the same) */
#define STOCK_DELAY_MS               0x08036B70  /* for test/boot.py: the two busy waits ... */
#define STOCK_DELAY_US               0x08036BE0
#define STOCK_ERROR                  0x08016C1C  /* the error box */
#define STOCK_REFRESH                0x08058068  /* ... and LVGL's refresh timer */

/* fonts */
#define FONT_20                      0x08067778  /* text, 20 px */
#define FONT_17                      0x08064F34  /* text, 17 px */
#define FONT_42                      0x0807E928  /* the big digits tools/mkfont.py scales down */

/* variables and widget handles */
#define A_CAMERA                     0x20000AE5  /* 1 = a camera is talking on the shoe */
#define A_FLASH_MODE                 0x20000AFB  /* bits 0-1: 0 TTL, 1 M, 2 Multi */
#define A_POWER                      0x20000B07  /* tenths of a stop under full */
#define A_BAND_HOLD                  0x20000B80  /* 1 = the band is kept off */
#define A_GN_LOW                     0x20000B81  /* 1 = the wide panel is out: the lower guide number */
#define A_SCREEN_NO                  0x20000BE7  /* 0 = the main screen without wireless */
#define A_FEET                       0x2000157D
#define A_SET_KEY                    0x20001040  /* SET as last read */
#define A_DIAL_GROUP                 0x20001054  /* LVGL's focus group */
#define A_TICK                       0x20001100  /* LVGL's clock, ms */
#define A_LOCKED                     0x20000B88  /* 1 = Godox's lock is on (the panel's lock tile); a held SET unlocks */
#define A_LOCKS                      0x200000A6  /* bit 1: the wheel is ignored, just after "turn the dial to unlock" */
#define A_MAIN_SCREEN                0x20000C28  /* widget handles from here on */
#define A_VALUE_BOX                  0x200019AC
#define A_PW_SLIDER                  0x200019C0
#define A_BTN_PLUS                   0x200019E8
#define A_BTN_MINUS                  0x200019F0
#define A_PULL_DOWN                  0x20001898
#define A_PACKED                     0x2000123C  /* the packer's buffer */
#define A_ERROR                      0x20000B6D  /* bits 0-3: the error number (test/boot.py) */
#define A_FINGER                     0x20001048  /* LVGL's pointer device (test/boot.py) */
#define A_REFRESHED                  0x20001084  /* LVGL's refresh state; the display is at +4 (test/boot.py) */

/* what the patch bends or owns */
#define SITE_BAND                    0x0805424C
#define SITE_UP                      0x0801446A
#define SITE_DOWN                    0x08014482
#define SITE_MENU                    0x0801E2C4
#define SITE_UNPACK                  0x08023A2C
#define SITE_PACK_SAVER              0x0802A1BA
#define SITE_PACK_TRIGGER            0x0801FF1C
#define SITE_READ_PTR                0x08050354
#define IMAGE_END                    0x0809BEE4
#define OWN_RAM                      0x2001FC00

/* what is not the same on all: the file, the guide number (24 x log2), the pins (port and bit), the unlock
   screen, the bytes to a glyph in LVGL's fonts, the model mark in front of the application (the iT32s restart on a wrong one) */
#define PAYLOAD_END                  0x000E1000
#define GN_OPEN                      0x0000005F
#define GN_WIDE                      0x0000004C
#define PIN_WHEEL_A                  0x0000002F
#define PIN_WHEEL_B                  0x00000070
#define PIN_SET                      0x0000002E
#define PIN_MENU                     0x00000021
#define UNLOCK                       0x0000000D
#define FONT_GLYPH                   0x00000010
#define BOOT_MARK                    0x551A0901
#define PIN_POWER                    0x0000002D
#define PORT_A                       0x00000010
