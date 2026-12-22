/* iT30ProL_V1.01: where the patch finds things. Made by tools/mkmodels.py; do not edit. */
/* stock image: MD5 0141cb729796a76ea624df3811ebfba8 */

/* routines */
#define LV_OBJ_CREATE                0x0803C9E0  /* LVGL v8, under its own names */
#define LV_LABEL_CREATE              0x0803A638
#define LV_LABEL_SET_TEXT            0x0803B3AC
#define LV_LABEL_SET_TEXT_FMT        0x0803B422
#define LV_OBJ_ALIGN                 0x0803C0CE
#define LV_OBJ_SET_SIZE              0x080402A0
#define LV_OBJ_ADD_FLAG              0x0803BF96
#define LV_OBJ_CLEAR_FLAG            0x0803C8BE
#define LV_OBJ_ADD_EVENT_CB          0x0803BEF8
#define LV_OBJ_GET_CHILD             0x0803D3C0
#define LV_OBJ_SET_LOCAL_STYLE_PROP  0x080400C0
#define LV_OBJ_INVALIDATE_AREA       0x0803EBD0
#define LV_INDEV_GET_ACT             0x08039D04
#define LV_INDEV_GET_GESTURE_DIR     0x08039D10
#define LV_EVENT_GET_CODE            0x080380CC
#define LV_EVENT_GET_TARGET          0x08038144
#define STOCK_DRAWER                 0x0800E8B8  /* draws the distance band */
#define STOCK_READ                   0x0802C324  /* LVGL's encoder input: SET */
#define STOCK_UP                     0x08014A84  /* the wheel, one direction */
#define STOCK_DOWN                   0x0800E0AC  /* the wheel, the other */
#define STOCK_MENU                   0x08017470  /* what the MENU key does */
#define STOCK_UNPACK                 0x080310E4  /* settings record -> variables */
#define STOCK_PACK                   0x0800DDEC  /* variables -> settings record */
#define STOCK_SAVE_SOON              0x0801D4B0  /* "a setting changed" */
#define STOCK_SAVER                  0x0801D4C0  /* writes a record to flash */
#define STOCK_TRIGGER                0x08016BA0  /* decides when */
#define STOCK_LOADER                 0x0801906C  /* reads the newest record at start-up (only test/emulate.py uses it) */
#define STOCK_SCATTER                0x0800C190  /* sets up RAM at start-up (the same) */
#define STOCK_DELAY_MS               0x08027988  /* for test/boot.py: the two busy waits ... */
#define STOCK_DELAY_US               0x080279FC
#define STOCK_ERROR                  0x0800FD54  /* the error box */
#define STOCK_REFRESH                0x08047AA4  /* ... and LVGL's refresh timer */

/* fonts */
#define FONT_20                      0x08054D50  /* text, 20 px */
#define FONT_17                      0x08052CA0  /* text, 17 px */
#define FONT_42                      0x0806AF10  /* the big digits tools/mkfont.py scales down */

/* variables and widget handles */
#define A_CAMERA                     0x20000570  /* 1 = a camera is talking on the shoe */
#define A_FLASH_MODE                 0x20000584  /* bits 0-1: 0 TTL, 1 M, 2 Multi */
#define A_POWER                      0x20000590  /* tenths of a stop under full */
#define A_BAND_HOLD                  0x20000602  /* 1 = the band is kept off */
#define A_GN_LOW                     0x20000603  /* 1 = the wide panel is out: the lower guide number */
#define A_SCREEN_NO                  0x2000065F  /* 0 = the main screen without wireless */
#define A_FEET                       0x20000F25
#define A_SET_KEY                    0x20000A50  /* SET as last read */
#define A_DIAL_GROUP                 0x20000A64  /* LVGL's focus group */
#define A_TICK                       0x20000B10  /* LVGL's clock, ms */
#define A_LOCKED                     0x2000060A  /* 1 = Godox's lock is on (the panel's lock tile); a held SET unlocks */
#define A_LOCKS                      0x2000007A  /* bit 1: the wheel is ignored, just after "turn the dial to unlock" */
#define A_MAIN_SCREEN                0x20000698  /* widget handles from here on */
#define A_VALUE_BOX                  0x200012E8
#define A_PW_SLIDER                  0x200012FC
#define A_BTN_PLUS                   0x20001324
#define A_BTN_MINUS                  0x2000132C
#define A_PULL_DOWN                  0x2000122C
#define A_PACKED                     0x20000C04  /* the packer's buffer */
#define A_ERROR                      0x200005EF  /* bits 0-3: the error number (test/boot.py) */
#define A_FINGER                     0x20000A58  /* LVGL's pointer device (test/boot.py) */
#define A_REFRESHED                  0x20000A94  /* LVGL's refresh state; the display is at +4 (test/boot.py) */

/* what the patch bends or owns */
#define SITE_BAND                    0x08044A0C
#define SITE_UP                      0x0800DD2A
#define SITE_DOWN                    0x0800DD34
#define SITE_MENU                    0x080153FC
#define SITE_UNPACK                  0x080190DC
#define SITE_PACK_SAVER              0x0801D4CA
#define SITE_PACK_TRIGGER            0x08016BC4
#define SITE_READ_PTR                0x08040B8C
#define IMAGE_END                    0x0809B540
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
