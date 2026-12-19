/* Bounce (bounce.c), as ui.c and test/bounce_host.c see it. */
#ifndef BOUNCE_H
#define BOUNCE_H
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

enum { SHOTS = 12, BOARD_W = 6 };
enum { AIMING, FLYING, LOOKING, OVER };

typedef struct { u8 x, len, amp, up; u16 period; } board;      /* hangs from the ceiling or stands on the floor; amp: goes up and down */
typedef struct { u8 x, w, up; } cloth;                         /* black, on the ceiling or the floor */
typedef struct { u8 kind, need, boards, cloths; short x, y; board board[2]; cloth cloth[2]; } room;

typedef struct {
    u32 seed, now, since, clicked;             /* since: when this phase began */
    room room;
    u8 phase, stage, tries, shots;
    u8 film[SHOTS];
    signed char aim, ghost_aim, off;           /* off: bounces too many, or too few, in the last shot */
    u8 touched, ghost, banner, n, fate, shown_print, frame_due;
    u8 best_before;                            /* in tens, as it was when this game began: ui.c sets it */
    short shown, x, ghost_x, wipe;             /* the head's tilt in 1/16 click; where the light is */
    u32 part, frames, flown;
} game;

/* A piece of the screen to paint: x0 ... y1 of it, in a buffer that begins at left, top. */
typedef struct { u16 *pixels; int left, top, stride, x0, y0, x1, y1; } canvas;

void bounce_start(game *g, u32 now);
void bounce_frame(game *g, u32 now);
void bounce_dial(game *g, int dir, u32 now);
void bounce_set(game *g, u32 now);
void bounce_paint(game *g, const canvas *c);
int bounce_score(const game *g);
void bounce_dirty(int x0, int y0, int x1, int y1);             /* ui.c: this part has to be painted again */

#ifdef HOST_TEST
#define BOUNCE_SMALL 0                         /* test/host.c does not paint it; test/bounce.py does, with the real fonts */
#define BOUNCE_LARGE 0
#else
#define BOUNCE_SMALL ((const void *)FONT_17)
#define BOUNCE_LARGE ((const void *)FONT_20)
#endif
#endif
