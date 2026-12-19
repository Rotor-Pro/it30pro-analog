/* Bounce: a little game for the wheel and SET. One click past the highest film
 * speed in the settings.
 *
 * A room seen from the side: the flash on the left, somebody on the right who
 * wants to be lit with an exact number of bounces. The wheel tilts the flash,
 * SET fires it; ceiling and floor throw the light back, black swallows it. Each
 * bounce takes a stop, so one too few is too bright and one too many too dark.
 * Twelve shots, and the twelve pictures at the end.
 *
 * It paints its own pixels, into the buffer LVGL is about to send to the display,
 * and asks for a new picture only where something moves. ui.c owns the box it
 * paints in and says when it starts, when a wheel click or SET comes, and when
 * time has passed. Whole numbers only; all the memory it has is struct game.
 */
#include "bounce.h"
#include "bounce_art.h"

/* ---- to be tuned by hand, on the flash --------------------------------------- */
enum { TILT = 288,                             /* what one click tilts the light: 1/4096 of a pixel up per pixel across. 288 = 17 px at the far end */
       CLICKS = 36,                            /* so many clicks from level to steepest */
       QUICK = 60, QUICK_CLICKS = 2,           /* ms: a click that comes sooner than this after the last counts as two */
       LIGHT = 620 };                          /* how fast the light flies, pixels a second */

enum { TOP = 27, FLOOR = 161, SPAN = FLOOR - TOP,   /* ceiling and floor */
       FX = 40, FY = 96,                       /* where the flash's head turns */
       END = 312,                              /* past this the light is gone */
       WIDE = 320, TALL = 172,
       TRIES = 3 };                            /* what a second and a third try are still worth: WORTH */
static const u8 WORTH[TRIES] = { 10, 6, 3 };   /* tens of points */
/* ms: the flash glows, the goal comes up, the print comes up, on to the next, a room comes in */
enum { HOT = 120, BANNER_IN = 350, PRINT_IN = 220, NEXT = 2200, WIPE_MS = 350 };
enum { GOES_ON, SWALLOWED, LIT, PAST };        /* what becomes of the light */

/* RGB565 */
#define RGB(r, g, b) (((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3)
#define GREY(q) RGB((q) * 17, (q) * 17, (q) * 17)   /* 0 ... 15 */
enum { BLACK = 0, WHITE = 0xFFFF, GREEN = RGB(53, 199, 89), ORANGE = RGB(253, 159, 10), EMBER = RGB(122, 77, 5) };

/* ---- numbers ------------------------------------------------------------------ */
static int lim(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }
static int magnitude(int v) { return v < 0 ? -v : v; }
static u32 chance(game *g)                     /* xorshift */
{
    g->seed ^= g->seed << 13; g->seed ^= g->seed >> 17; g->seed ^= g->seed << 5;
    return g->seed;
}
static int pick(game *g, int lo, int hi) { return lo + (int)(chance(g) % (u32)(hi - lo + 1)); }
static int root(int v)
{
    int r = 0, b = 1 << 14;
    for (; b; b >>= 1)
        if ((r + b) * (r + b) <= v)
            r += b;
    return r;
}

/* ---- the light's way -------------------------------------------------------------
 * Unfolded it is a straight line: v falls or rises by `slope` (1/4096 px) with each
 * pixel across, and every SPAN it crosses is a bounce. Folding it back gives the
 * height; which leg of the zigzag it is on, the bounces so far. */
typedef struct { int y, n; } spot;
static spot along(int slope, int x)
{
    int v = ((FY - TOP) << 12) - slope * (x - FX), n = v >= 0 ? v / (SPAN << 12) : -((-v - 1) / (SPAN << 12)) - 1;
    spot s;
    v -= n * (SPAN << 12);
    s.y = TOP + ((n & 1 ? (SPAN << 12) - v : v) + 2048) / 4096;
    s.n = magnitude(n);
    return s;
}
static int turn_x(int slope, int k)            /* where the k-th bounce is, k = 1 ... */
{
    int far = slope > 0 ? FY - TOP + (k - 1) * SPAN : k * SPAN - (FY - TOP);
    return slope ? FX + (far << 12) / magnitude(slope) : 0x7FFF;
}
static int turn_up(int slope, int k) { return (k & 1) == (slope > 0); }   /* at the ceiling? */
static int flatness(int slope)                 /* how much of a step along the light goes across, in 1/256: the cosine */
{
    int s = slope / 16;
    return 65536 / root(65536 + s * s);
}
static int tilt(int aim) { return aim * TILT; }

static int board_len(const board *b, u32 t)    /* boards may go up and down: a sine, as near as two parabolas come */
{
    int p, s;
    if (!b->amp)
        return b->len;
    p = (int)((t % b->period) * 1024 / b->period);
    s = (p & 511) * (512 - (p & 511)) / 256;   /* 0 ... 256 */
    return b->len + ((p & 512 ? -s : s) * b->amp) / 256;
}

/* The light is at x, having bounced *n times until now. What comes of it? */
static int meets(const room *r, int slope, int x, int *n, u32 t, int still)
{
    spot s = along(slope, x);
    int i;
    for (; *n < s.n; ++*n) {
        int tx = turn_x(slope, *n + 1), up = turn_up(slope, *n + 1);
        for (i = 0; i < r->cloths; i++)
            if (r->cloth[i].up == up && tx >= r->cloth[i].x && tx < r->cloth[i].x + r->cloth[i].w)
                return SWALLOWED;
    }
    if (magnitude(x - r->x) < BODY_W / 2 && s.y > r->y - BODY_H && s.y < r->y)
        return LIT;
    for (i = 0; i < r->boards; i++) {
        const board *b = &r->board[i];
        if (x >= b->x && x < b->x + BOARD_W && !(still && b->amp)) {
            int l = board_len(b, t);
            if (b->up ? s.y > FLOOR - l : s.y < TOP + l)
                return SWALLOWED;
        }
    }
    return x >= END ? PAST : GOES_ON;
}
static int start_x(int slope) { return FX + 12 * flatness(slope) / 256; }

/* All of a shot at once: the bounces it lights the subject with, or -1. Rooms are
   found by trying every click, so this skips the empty air between the things. */
static int shoot(const room *r, int aim, u32 t)
{
    int slope = tilt(aim), x = start_x(slope), n = 0, what, i, next;
    u32 ms16 = 16 * 1000 * 256 / LIGHT / (u32)flatness(slope), t16 = t * 16;   /* a pixel across, in 1/16 ms */
    while (!(what = meets(r, slope, x, &n, t16 / 16, 0))) {
        next = END;
        for (i = 0; i < r->boards; i++)
            if (x < r->board[i].x + BOARD_W - 1)
                next = lim(r->board[i].x, x + 1, next);
        if (x < r->x + BODY_W / 2 - 1)
            next = lim(r->x - BODY_W / 2 + 1, x + 1, next);
        t16 += (next - x) * ms16;
        x = next;
    }
    return what == LIT ? n : -1;
}

/* ---- rooms ------------------------------------------------------------------------ */
enum { ANY = 99 };                             /* no old aim to rule out */

/* A room that can be solved by at least two neighbouring clicks, and not by the
   aim that is set already: that would make it no room at all. */
static void furnish(game *g, int old)
{
    room *r = &g->room;
    int stage = g->stage, tries, i, a, k, moments;
    for (tries = 0; ; tries++) {
        int fine = 0, right = 0, stale = 0;
        r->kind = pick(g, 0, KINDS - 1);
        r->x = pick(g, 234, 284);
        r->y = stage >= 2 && pick(g, 0, 9) < 6 ? pick(g, 96, 140) : FLOOR;      /* on a plinth */
        r->need = stage <= 2 ? stage : stage == 3 ? pick(g, 1, 2) : stage <= 6 ? pick(g, 1, 3) : pick(g, 2, r->x > 258 ? 4 : 3);
        r->boards = stage >= 6 ? pick(g, 1, 2) : stage >= 3;
        for (i = 0; i < r->boards; i++) {
            r->board[i].x = pick(g, 96, r->x - 44);
            r->board[i].len = pick(g, 34, stage >= 5 ? 84 : 66);
            r->board[i].up = pick(g, 0, 1);
            r->board[i].amp = 0;
        }
        if (r->boards == 2 && magnitude(r->board[0].x - r->board[1].x) < 30)
            continue;
        if (stage >= 5 && pick(g, 0, 1)) {
            r->board[0].amp = pick(g, 12, 22);
            r->board[0].period = pick(g, 3300, 5700);
        }
        r->cloths = stage >= 4 ? pick(g, 0, 2) : 0;
        for (i = 0; i < r->cloths; i++) {
            r->cloth[i].x = pick(g, 70, 200);
            r->cloth[i].w = pick(g, 24, 52);
            r->cloth[i].up = pick(g, 0, 1);
        }
        if (old != ANY && old && tries > 20 && tries & 1) {   /* an aim that works nearly everywhere: black where it bounces */
            r->cloths = 1;
            r->cloth[0].x = lim(turn_x(tilt(old), 1) - 18, 44, 226);
            r->cloth[0].w = 36;
            r->cloth[0].up = old > 0;
        }
        moments = r->boards && r->board[0].amp ? 4 : 1;
        for (k = 0; k < moments; k++) {
            u32 t = k * r->board[0].period / 4;
            int run = 0, best = 0;
            for (a = -CLICKS; a <= CLICKS; a++)
                if (shoot(r, a, t) == r->need) {
                    right++;
                    if (++run > best)
                        best = run;
                    if (old != ANY && magnitude(a - old) <= 2)
                        stale = 1;
                } else
                    run = 0;
            fine += best >= (stage < 4 && tries < 200 ? 3 : 2);
        }
        if (stale && tries < 400)
            continue;
        if (2 * fine >= moments && (right <= (stage < 3 ? 24 : 12) * moments || tries > 400))
            return;
    }
}

static void all(void) { bounce_dirty(0, 0, WIDE - 1, TALL - 1); }
static void floor_to_ceiling(void) { bounce_dirty(0, TOP - 6, WIDE - 1, TALL - 1); }

static void enter_room(game *g, int old)
{
    furnish(g, old);
    g->tries = g->touched = g->ghost = 0;
    g->phase = AIMING;
    g->since = g->now;
    g->wipe = 0;
    all();
}

void bounce_start(game *g, u32 now)
{
    u32 seed = g->seed ^ now * 2654435761u;
    u8 *p = (u8 *)g;
    u32 i;
    for (i = 0; i < sizeof *g; i++)
        p[i] = 0;
    g->seed = seed ? seed : 1;
    g->now = now;
    g->stage = 1;
    enter_room(g, 0);
}

/* ---- the film ---------------------------------------------------------------------
 * A shot: bits 0-2 who, bits 3-5 the exposure (3 = right), bits 6-7 the try it was,
 * or 3 for a miss. */
enum { MISS = 3 };
static int who(u8 f) { return f & 7; }
static int exposure(u8 f) { return f >> 3 & 7; }
static int attempt(u8 f) { return f >> 6; }
int bounce_score(const game *g)                /* in tens */
{
    int i, s = 0;
    for (i = 0; i < g->shots; i++)
        if (attempt(g->film[i]) != MISS)
            s += WORTH[attempt(g->film[i])];
    return s;
}

static void goal_dirty(const room *r) { bounce_dirty(r->x - 50, r->y - BODY_H - 22, WIDE - 1, r->y - BODY_H - 2); }

static void expose(game *g, int what)          /* the light has arrived, or not */
{
    int over = what == LIT ? lim(g->room.need - g->n, -3, 3) : -3;
    g->film[g->shots++] = g->room.kind | (over + 3) << 3 | (what == LIT && g->n == g->room.need ? g->tries : MISS) << 6;
    g->fate = what;
    g->off = what == LIT ? g->n - g->room.need : 0;
    if (g->tries < TRIES - 1)
        g->tries++;
    g->ghost = 1;
    g->ghost_aim = g->aim;
    g->ghost_x = g->x;
    g->phase = LOOKING;
    g->since = g->now;
    g->shown_print = 0;
    bounce_dirty(g->x - 4, TOP, g->x + 4, FLOOR);          /* the light itself is gone */
    bounce_dirty(g->room.x - BODY_W / 2, g->room.y - BODY_H, g->room.x + BODY_W / 2, g->room.y);
    bounce_dirty(0, 0, WIDE - 1, TOP - 3);                 /* a frame more on the film */
    goal_dirty(&g->room);
}

static void onward(game *g)
{
    int hit = attempt(g->film[g->shots - 1]) != MISS;
    if (g->shots == SHOTS) {
        g->phase = OVER;
        g->since = g->now;
        all();
    } else if (hit) {
        if (g->stage < 99)
            g->stage++;
        enter_room(g, g->aim);
    } else {
        g->phase = AIMING;
        g->since = g->now;
        all();
    }
}

/* ---- what the player does ------------------------------------------------------------ */
void bounce_dial(game *g, int dir, u32 now)
{
    int k = now - g->clicked < QUICK ? QUICK_CLICKS : 1;
    g->clicked = now;
    if (g->phase != AIMING)
        return;
    if (!g->touched) {
        g->touched = 1;
        floor_to_ceiling();
    }
    g->aim = lim(g->aim + dir * k, -CLICKS, CLICKS);
}

void bounce_set(game *g, u32 now)
{
    if (g->phase == AIMING && g->wipe >= WIDE) {
        g->touched = 1;
        g->shown = g->aim * 16;
        g->x = start_x(tilt(g->aim));
        g->part = g->n = 0;
        g->phase = FLYING;
        g->since = now;
        floor_to_ceiling();
    } else if (g->phase == LOOKING && now - g->since > 500)
        onward(g);
    else if (g->phase == OVER && now - g->since > 700)
        bounce_start(g, now);
}

/* ---- time ------------------------------------------------------------------------- */


void bounce_frame(game *g, u32 now)
{
    const room *r = &g->room;
    u32 dt = now - g->now, i;
    if (dt > 100)                              /* the flash has been away: no jump */
        g->since += dt - 100, dt = 100;
    g->now = now;

    for (i = 0; i < r->boards; i++)
        if (r->board[i].amp && g->phase != OVER) {
            const board *b = &r->board[i];
            int lo = b->len - b->amp - 2, hi = b->len + b->amp + 2;
            bounce_dirty(b->x, b->up ? FLOOR - hi : TOP + lo, b->x + BOARD_W - 1, b->up ? FLOOR - lo : TOP + hi);
        }

    switch (g->phase) {
    case AIMING: {
        int want = g->aim * 16;
        if (g->wipe < WIDE) {                  /* the room comes in from the left */
            int was = g->wipe;
            g->wipe = lim((int)((now - g->since) * WIDE / WIPE_MS), was + 1, WIDE);
            bounce_dirty(was, TOP - 6, g->wipe - 1, TALL - 1);
        } else if (!g->touched && !g->ghost && !g->banner && now - g->since > BANNER_IN) {
            g->banner = 1;
            floor_to_ceiling();
        }
        if (g->touched)
            g->banner = 0;
        if (g->shown != want) {                /* the head follows the wheel, softly */
            int d = want - g->shown;
            g->shown += magnitude(d) < 4 ? d : d / 2;
            floor_to_ceiling();
        }
        break;
    }
    case FLYING: {
        int slope = tilt(g->aim), was = g->x, n0 = g->n, what = GOES_ON, n = g->n, lo, hi, x;
        if (now - g->since >= HOT && now - dt - g->since < HOT)
            bounce_dirty(FX - 26, FY - 22, FX + 20, FY + 22);
        g->part += dt * LIGHT * (u32)flatness(slope) / 1000;
        for (; g->part >= 256 && !what; g->part -= 256) {
            what = meets(r, slope, ++g->x, &n, now, 0);
            g->n = n;
        }
        lo = FLOOR, hi = TOP;                  /* what has changed: the last stretch of the light, with its head */
        for (x = was - 4; x <= g->x + 2; x++) {
            int y = along(slope, x).y;
            lo = y < lo ? y : lo, hi = y > hi ? y : hi;
        }
        bounce_dirty(was - 6, lo - 5, g->x + 5, hi + 5);
        for (; n0 < g->n; n0++) {              /* a bounce: its glow, its number, and the count */
            int tx = turn_x(slope, n0 + 1), up = turn_up(slope, n0 + 1);
            bounce_dirty(tx - 48, up ? TOP - 2 : FLOOR - 48, tx + 48, up ? TOP + 48 : FLOOR + 2);
            goal_dirty(r);
        }
        g->frame_due = 1;
        g->flown += dt;
        if (what)
            expose(g, what);
        break;
    }
    case LOOKING:
        if (!g->shown_print && now - g->since > PRINT_IN) {
            g->shown_print = 1;
            all();
        }
        if (now - g->since > NEXT)
            onward(g);
        break;
    }
}

/* ---- painting ------------------------------------------------------------------------
 * Everything is clipped to the piece LVGL asks for; a pixel is a u16. */
static void box(const canvas *c, int x, int y, int w, int h, int colour)
{
    int x1 = x + w > c->x1 + 1 ? c->x1 + 1 : x + w, y1 = y + h > c->y1 + 1 ? c->y1 + 1 : y + h, i;
    if (x < c->x0) x = c->x0;
    if (y < c->y0) y = c->y0;
    for (; y < y1; y++) {
        u16 *p = c->pixels + (y - c->top) * c->stride + x - c->left;
        for (i = x; i < x1; i++)
            *p++ = colour;
    }
}
static void frame(const canvas *c, int x, int y, int w, int h, int t, int colour)
{
    box(c, x, y, w, t, colour); box(c, x, y + h - t, w, t, colour);
    box(c, x, y, t, h, colour); box(c, x + w - t, y, t, h, colour);
}
static int half(const u8 *p, int i) { return i & 1 ? p[i >> 1] & 15 : p[i >> 1] >> 4; }
static int mix(int colour, int a)              /* a fifteenths of it, on black */
{
    return ((colour >> 11) * a / 15) << 11 | ((colour >> 5 & 63) * a / 15) << 5 | (colour & 31) * a / 15;
}

/* Godox's own letters: an LVGL font, 4 bits a pixel. Returns the width; c = 0 only measures. */
#if FONT_GLYPH == 16                           /* LVGL built for large fonts: the iT32 */
typedef struct { u32 at, advance; u16 w, h; short x, y; } glyph;
#define FIRST_BIT(g) (g)->at
#define ADVANCE(g)   (g)->advance
#else
typedef struct { u32 at_advance; u8 w, h; signed char x, y; } glyph;
#define FIRST_BIT(g) ((g)->at_advance & 0xFFFFF)
#define ADVANCE(g)   ((g)->at_advance >> 20)
#endif
typedef struct { const u8 *bits; const glyph *glyphs; const u8 *maps; u32 kern; u16 kern_scale, info; } font_dsc;
static int glyph_of(const font_dsc *f, u32 code)
{
    int i, k, n = f->info & 0x1FF;
    for (i = 0; i < n; i++) {
        const u8 *m = f->maps + 20 * i;
        u32 rel = code - *(const u32 *)m;
        int first = *(const u16 *)(m + 6), kind = m[18], count = *(const u16 *)(m + 16);
        const u16 *codes = *(const u16 *const *)(m + 8);
        if (rel >= *(const u16 *)(m + 4))
            continue;
        if (kind == 2)
            return first + rel;
        if (kind == 0)
            return first + (*(const u8 *const *)(m + 12))[rel];
        for (k = 0; k < count; k++)
            if (codes[k] == rel)
                return first + (kind == 3 ? k : (*(const u16 *const *)(m + 12))[k]);
    }
    return 0;
}
static int text(const canvas *c, const void *font, const char *s, int x, int y, int colour)
{
    const font_dsc *f = *(const font_dsc *const *)((const u8 *)font + 16);
    int line = *(const short *)((const u8 *)font + 8), base = *(const short *)((const u8 *)font + 10), x0 = x;
    for (; *s; s++) {
        int id = glyph_of(f, (u8)*s), i, j;
        const glyph *g = f->glyphs + id;
        if (!id)
            continue;
        if (c) {
            int w = g->w, h = g->h, gx = x + g->x, gy = y + line - base - h - g->y;
            const u8 *bits = f->bits + FIRST_BIT(g);
            if (gx <= c->x1 && gx + w > c->x0 && gy <= c->y1 && gy + h > c->y0)
                for (j = 0; j < h; j++)
                    for (i = 0; i < w; i++) {
                        int v = half(bits, j * w + i);
                        if (v)
                            box(c, gx + i, gy + j, 1, 1, mix(colour, v));
                    }
        }
        x += (int)(ADVANCE(g) + 8) >> 4;
    }
    return x - x0;
}
enum { AT_MIDDLE, AT_RIGHT };
static void say(const canvas *c, const void *font, const char *s, int x, int y, int colour, int at)
{
    int w = text(0, font, s, 0, 0, 0);
    text(c, font, s, at == AT_MIDDLE ? x - w / 2 : x - w, y, colour);
}

/* words with numbers in them */
static char *put(char *to, const char *s) { while (*s) *to++ = *s++; *to = 0; return to; }
static char *put_number(char *to, int v)
{
    char digit[8];
    int n = 0;
    do digit[n++] = '0' + v % 10; while (v /= 10);
    while (n) *to++ = digit[--n];
    *to = 0;
    return to;
}
static char *put_bounces(char *to, int n) { return put(put_number(to, n), n == 1 ? " bounce" : " bounces"); }

static void glow(const canvas *c, int x, int up, int k)   /* light on the ceiling or the floor, fainter with each bounce */
{
    static const u8 STRENGTH[4] = { 15, 10, 6, 4 };
    int i, j, y = up ? TOP : FLOOR, full = STRENGTH[k > 3 ? 3 : k];
    for (j = 0; j < 46; j += 1) {
        int py = up ? y + j : y - j, x0 = x - 46 < c->x0 ? c->x0 : x - 46, x1 = x + 46 > c->x1 ? c->x1 : x + 46;
        if (py < c->y0 || py > c->y1)
            continue;
        for (i = x0; i <= x1; i++) {
            int d = (i - x) * (i - x) + j * j, v = 46 * 46 - d;
            if (v > 0) {
                v = v / 46 * v / 46 * full / (46 * 46) / 2;     /* falls off smoothly; half white at the most */
                if (v)
                    box(c, i, py, 1, 1, GREY(v));
            }
        }
    }
}

static void photograph(const canvas *c, u8 shot, int x, int y, int big)
{
    const u8 *curve = CURVE[exposure(shot)], *bits = PRINT[who(shot)];
    int i, j;
    for (j = 0; j < PRINT_H; j++)
        for (i = 0; i < PRINT_W; i++)
            box(c, x + i * big, y + j * big, big, big, GREY(curve[half(bits, j * PRINT_W + i)]));
}

static void body(const canvas *c, const room *r, int lit)   /* lit: 0 ... 16 */
{
    int i, j, x = r->x - BODY_W / 2, y = r->y - BODY_H;
    for (j = 0; j < BODY_H; j++)
        for (i = 0; i < BODY_W; i++) {
            int v = half(BODY[r->kind], j * BODY_W + i);
            if (v)
                box(c, x + i, y + j, 1, 1, GREY(lim((29 + v * (66 + lit * 12)  / 15 + 8) / 16, 1, 15)));
        }
}

static void shell(const canvas *c, const game *g)
{
    const room *r = &g->room;
    int i, k, x;
    box(c, 0, TOP - 2, WIDE, 2, GREY(8));
    box(c, 0, FLOOR + 1, WIDE, 2, GREY(8));
    for (i = 0; i < r->cloths; i++) {          /* black cloth: hatched, no line */
        const cloth *b = &r->cloth[i];
        int y = b->up ? TOP - 2 : FLOOR + 1;
        box(c, b->x, y, b->w, 2, BLACK);
        for (x = 0; x < b->w; x++) {
            k = x & 3;
            box(c, b->x + x, b->up ? y + 1 - k : y + k, 1, 1, GREY(5));
        }
    }
    if (r->y < FLOOR) {
        box(c, r->x - 14, r->y, 28, FLOOR - r->y + 1, GREY(3));
        box(c, r->x - 16, r->y, 32, 2, GREY(5));
    }
    for (i = 0; i < r->boards; i++) {
        const board *b = &r->board[i];
        int l = board_len(b, g->now);
        box(c, b->x, b->up ? FLOOR + 1 - l : TOP, BOARD_W, l, GREY(4));
        box(c, b->x, b->up ? FLOOR + 1 - l : TOP + l - 1, BOARD_W, 1, GREY(6));
    }
}

static void flash_head(const canvas *c, const game *g)
{
    int slope = g->shown * TILT / 16, co = flatness(slope), si = -slope / 16 * co / 256, x, y;
    int hot = g->phase == FLYING && g->now - g->since < HOT;
    box(c, FX - 14, FY + 6, 3, FLOOR - FY - 5, GREY(5));
    box(c, FX - 20, FLOOR - 1, 15, 2, GREY(5));
    for (y = -20; y <= 20; y++)
        for (x = -20; x <= 20; x++) {
            int u = (x * co + y * si) / 32, v = (y * co - x * si) / 32;     /* along the head, and across it: eighths */
            int front = u > 12, half_wide = front ? 54 : 42;
            if (u >= -124 && u <= 44 && v >= -half_wide && v <= half_wide)
                box(c, FX - 4 + x, FY + y, 1, 1, front ? hot ? WHITE : ORANGE : GREY(13));
        }
}

static void number_at(const canvas *c, int k, int x, int up, int colour)   /* the k-th bounce, where it happens */
{
    char s[8];
    int w, y = up ? TOP + 9 : FLOOR - 27;
    put_number(s, k);
    w = text(0, BOUNCE_SMALL, s, 0, 0, 0);
    box(c, x - w / 2 - 2, y + 1, w + 4, 15, BLACK);
    say(c, BOUNCE_SMALL, s, x, y, colour, AT_MIDDLE);
}

/* The dotted line: all the way in the first two rooms, shorter with each room after. */
static void preview(const canvas *c, const game *g)
{
    const room *r = &g->room;
    int slope = g->shown * TILT / 16, co = flatness(slope), reach = g->stage <= 2 ? 2000 : lim(330 - 30 * (g->stage - 3), 120, 330);
    int x0 = start_x(slope), x = x0, last = x0 + reach * co / 256, n = 0, what = GOES_ON, right, l, k;
    while (x < last && !(what = meets(r, slope, x, &n, g->now, 1)))
        x++;
    right = what == LIT && n == r->need;
    for (l = 4; x0 + l * co / 256 < x; l += 9) {
        int px = x0 + l * co / 256;
        box(c, px - 1, along(slope, px).y - 1, 2, 2, right ? GREEN : l > reach - 36 ? EMBER : ORANGE);
    }
    for (k = 1; k <= n; k++)
        if (turn_x(slope, k) < x)
            number_at(c, k, turn_x(slope, k), turn_up(slope, k), right ? GREEN : GREY(9));
}

static void beam(const canvas *c, int slope, int to, int width, const u8 *shade)   /* darker with every bounce */
{
    int x;
    spot a = along(slope, start_x(slope)), b;
    for (x = start_x(slope); x < to; x++, a = b) {
        int lo, hi;
        b = along(slope, x + 1);
        lo = a.y < b.y ? a.y : b.y, hi = a.y < b.y ? b.y : a.y;
        if (b.n != a.n)                        /* into the corner */
            turn_up(slope, b.n) ? (lo = TOP) : (hi = FLOOR);
        box(c, x, lo, width, hi - lo + width, GREY(shade[a.n > 5 ? 5 : a.n]));
    }
}

static void film_strip(const canvas *c, const game *g)
{
    char s[12];
    int i, score = bounce_score(g);
    for (i = 0; i < SHOTS; i++) {
        int x = 18 + i * 11;
        if (i >= g->shots)
            frame(c, x, 9, 9, 7, 1, WHITE);
        else
            box(c, x, 9, 9, 7, attempt(g->film[i]) == 0 ? GREEN : attempt(g->film[i]) == MISS ? GREY(5) : ORANGE);
    }
    put(put_number(s, score), score ? "0" : "");
    say(c, BOUNCE_LARGE, s, 302, 3, WHITE, AT_RIGHT);
}

static void contact_sheet(const canvas *c, const game *g)
{
    char s[24];
    int i, good = 0, score = bounce_score(g), fresh = score && score > g->best_before;
    for (i = 0; i < 2; i++)
        box(c, 0, 28 + 38 * i, WIDE, 34, GREY(2));
    for (i = 0; i < SHOTS; i++) {
        int x = 18 + i % 6 * 48, y = i < 6 ? 32 : 70, t = attempt(g->film[i]);
        if (t != MISS) {
            good++;
            box(c, x - 1, y - 1, PRINT_W + 2, PRINT_H + 2, t ? ORANGE : GREEN);
        }
        photograph(c, g->film[i], x, y, 1);
    }
    put(put_number(s, score), score ? "0" : "");
    say(c, BOUNCE_LARGE, s, 160, 3, WHITE, AT_MIDDLE);
    put(put_number(s, good), " of 12 good");
    say(c, BOUNCE_LARGE, s, 160, 106, WHITE, AT_MIDDLE);
    put(put_number(put(s, "Best "), g->best_before), g->best_before ? "0" : "");
    text(c, BOUNCE_SMALL, fresh ? "New best" : s, 18, 136, fresh ? GREEN : GREY(8));
    i = text(0, BOUNCE_SMALL, "again", 0, 0, 0);
    text(c, BOUNCE_SMALL, "again", 302 - i, 136, GREY(8));
    say(c, BOUNCE_SMALL, "SET", 302 - i - 6, 136, ORANGE, AT_RIGHT);
#ifdef BOUNCE_MEASURE                          /* pictures a second while the light flew */
    put(put_number(s, g->flown ? (int)(g->frames * 1000u / g->flown) : 0), "/s");
    say(c, BOUNCE_SMALL, s, 160, 136, GREY(5), AT_MIDDLE);
#endif
}

static void print_comes_up(const canvas *c, const game *g)
{
    u8 f = g->film[g->shots - 1];
    int t = attempt(f), colour = t == 0 ? GREEN : t == MISS ? WHITE : ORANGE;
    char s[32], *p;
    box(c, 72, 40, 148, 100, BLACK);
    box(c, 100, 47, 92, 56, t == MISS ? GREY(5) : colour);
    photograph(c, f, 102, 49, 2);
    if (t != MISS)
        put(s, t ? "Got it" : "Perfect");
    else if (g->fate == LIT) {
        p = put_number(s, magnitude(g->off));
        put(p, g->off < 0 ? " too few: bright" : " too many: dark");
    } else
        put(s, g->fate == PAST ? "Missed it" : "Black takes the light");
    say(c, BOUNCE_SMALL, s, 146, 106, colour, AT_MIDDLE);
    if (t == MISS)
        put(s, "Try again");
    else
        put(put_number(put(s, "+"), WORTH[t]), "0");
    say(c, BOUNCE_SMALL, s, 146, 122, GREY(9), AT_MIDDLE);
}

void bounce_paint(game *g, const canvas *c)
{
    static const u8 LIGHTS[6] = { 15, 12, 9, 7, 5, 4 }, GHOST[6] = { 3, 3, 2, 2, 2, 2 };
    static const char *const NAME[KINDS] = { "person", "plant", "cat", "flower", "bike" };
    const room *r = &g->room;
    int slope = tilt(g->aim), k, w, x, y, light = g->phase == FLYING || (g->phase == LOOKING && !g->shown_print);
    char s[32];

    if (g->frame_due) {
        g->frame_due = 0;
        g->frames++;
    }
    box(c, 0, 0, WIDE, TALL, BLACK);
    if (g->phase == OVER) {
        contact_sheet(c, g);
        return;
    }
    if (c->y0 < TOP - 2)
        film_strip(c, g);
    if (c->y1 < TOP - 6)
        return;
    if (light)
        for (k = 1; k <= g->n; k++)
            glow(c, turn_x(slope, k), turn_up(slope, k), k - 1);
    shell(c, g);
    /* the subject, as bright as the light that reached it */
    k = g->phase == LOOKING && g->fate == LIT ? lim(16 - 5 * g->off, 2, 16) : 0;
    body(c, r, k);
    if (g->phase == AIMING && g->ghost)
        beam(c, tilt(g->ghost_aim), g->ghost_x, 1, GHOST);
    if (g->phase == AIMING)
        preview(c, g);
    if (light) {
        beam(c, slope, g->x, 2, LIGHTS);
        if (g->phase == FLYING)
            box(c, g->x - 2, along(slope, g->x).y - 2, 5, 5, WHITE);
        for (k = 1; k <= g->n; k++)
            number_at(c, k, turn_x(slope, k), turn_up(slope, k), k < r->need ? WHITE : k == r->need ? GREEN : ORANGE);
    }

    /* what the subject asks for; under way, how much of it has been done */
    if (g->phase == AIMING)
        put_bounces(s, r->need);
    else
        put_number(put(put_number(s, g->n), " of "), r->need);
    w = text(0, BOUNCE_SMALL, s, 0, 0, 0);
    x = lim(r->x + w / 2, 0, 306);
    y = r->y - BODY_H - 20;
    box(c, x - w - 2, y + 1, w + 4, 16, BLACK);
    text(c, BOUNCE_SMALL, s, x - w, y, g->phase == AIMING || g->n < r->need ? WHITE : g->n == r->need ? GREEN : ORANGE);

    flash_head(c, g);
    if (g->phase == AIMING && g->wipe < WIDE)
        box(c, g->wipe, TOP - 6, WIDE - g->wipe, TALL, BLACK);
    if (g->phase == AIMING && g->banner) {
        box(c, 66, 62, 160, 50, BLACK);
        put_bounces(s, r->need);
        say(c, BOUNCE_LARGE, s, 146, 66, GREEN, AT_MIDDLE);
        put(put(s, "to light the "), NAME[r->kind]);
        say(c, BOUNCE_SMALL, s, 146, 89, WHITE, AT_MIDDLE);
    }
    if (g->phase == LOOKING && g->shown_print)
        print_comes_up(c, g);
}
