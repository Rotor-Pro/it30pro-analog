// What tools/build.py does, in the browser: take Godox's stock image and add the film-camera screen to it.
// Needs patches.js (made by tools/mkweb.py). Nothing here talks to the network or to the flash.
'use strict';

const FW = { BASE: 0x0800C000, FREE_END: 0xA0000, MAGIC: [0xAA, 0x55, 0x66, 0x99, 0x77, 0x88, 0x22, 0x33] };

// ---- MD5 (the trailer of a Godox firmware file carries one, and the updater checks it)

function md5(bytes) {
  const S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21];
  const n = bytes.length, total = (((n + 8) >>> 6) + 1) * 64;
  const m = new Uint8Array(total), dv = new DataView(m.buffer), w = new Int32Array(16);
  m.set(bytes);
  m[n] = 0x80;
  dv.setUint32(total - 8, (n * 8) >>> 0, true);
  dv.setUint32(total - 4, Math.floor(n / 0x20000000), true);
  let a0 = 0x67452301, b0 = 0xEFCDAB89 | 0, c0 = 0x98BADCFE | 0, d0 = 0x10325476;
  for (let o = 0; o < total; o += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getInt32(o + 4 * i, true);
    let a = a0, b = b0, c = c0, d = d0;
    for (let i = 0; i < 64; i++) {
      let f, g;
      if (i < 16) { f = (b & c) | (~b & d); g = i; }
      else if (i < 32) { f = (d & b) | (~d & c); g = (5 * i + 1) & 15; }
      else if (i < 48) { f = b ^ c ^ d; g = (3 * i + 5) & 15; }
      else { f = c ^ (b | ~d); g = (7 * i) & 15; }
      f = (f + a + MD5_K[i] + w[g]) | 0;
      a = d; d = c; c = b;
      const s = S[(i >> 4) * 4 + (i & 3)];
      b = (b + ((f << s) | (f >>> (32 - s)))) | 0;
    }
    a0 = (a0 + a) | 0; b0 = (b0 + b) | 0; c0 = (c0 + c) | 0; d0 = (d0 + d) | 0;
  }
  const out = new Uint8Array(16);
  new DataView(out.buffer).setInt32(0, a0, true);
  new DataView(out.buffer).setInt32(4, b0, true);
  new DataView(out.buffer).setInt32(8, c0, true);
  new DataView(out.buffer).setInt32(12, d0, true);
  return out;
}
const MD5_K = Int32Array.from({ length: 64 }, (_, i) => Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296) | 0);
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');

// ---- the file

/** The trailer of a Godox firmware file: { payload length, name } or null. Checks the end mark and the MD5. */
function readTrailer(bytes) {
  const n = bytes.length;
  if (n < 26 || FW.MAGIC.some((b, i) => bytes[n - 8 + i] !== b)) return null;
  const nameLen = bytes[n - 10] | (bytes[n - 9] << 8), cut = n - (nameLen + 26);
  if (cut <= 0) return null;
  if (hex(md5(bytes.subarray(0, cut))) !== hex(bytes.subarray(cut, cut + 16))) return null;
  let name = '';
  for (let i = cut + 16; i < cut + 16 + nameLen && bytes[i]; i++) name += String.fromCharCode(bytes[i]);
  return { payload: cut, name };
}

/** What a file is: { kind: 'stock' | 'patched' | 'changed' | 'godox' | 'zip' | 'other', letter, name }. */
function look(bytes) {
  if (bytes[0] === 0x50 && bytes[1] === 0x4B) return { kind: 'zip' };
  const sum = hex(md5(bytes));
  for (const letter in PATCHES) {
    if (PATCHES[letter].stock === sum) return { kind: 'stock', letter };
    if (PATCHES[letter].patched === sum) return { kind: 'patched', letter };
  }
  const t = readTrailer(bytes);
  if (!t) return { kind: 'other' };
  // the build record of any version of this patch: "iT3d" in the flash behind the application
  for (let i = 0x80000; i < Math.min(FW.FREE_END, bytes.length) - 4; i++)
    if (bytes[i] === 0x69 && bytes[i + 1] === 0x54 && bytes[i + 2] === 0x33 && bytes[i + 3] === 0x64) return { kind: 'changed', name: t.name };
  return { kind: 'godox', name: t.name };
}

/** The firmware files (*.bin) in a zip archive, unpacked: [{ name, bytes }]. Godox's archives hold one, beside a PDF. */
async function unzip(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), found = [];
  let end = bytes.length - 22;
  while (end >= 0 && dv.getUint32(end, true) !== 0x06054B50) end--;              // the end of the central directory
  if (end < 0) throw new Error('not a zip archive');
  let at = dv.getUint32(end + 16, true);
  for (let n = dv.getUint16(end + 10, true); n > 0 && dv.getUint32(at, true) === 0x02014B50; n--) {
    const method = dv.getUint16(at + 10, true), packed = dv.getUint32(at + 20, true), local = dv.getUint32(at + 42, true);
    const nameLen = dv.getUint16(at + 28, true), name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + nameLen));
    if (/\.bin$/i.test(name)) {
      const from = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true), data = bytes.subarray(from, from + packed);
      if (method === 0) found.push({ name: name.split('/').pop(), bytes: data.slice() });
      else if (method === 8) found.push({ name: name.split('/').pop(), bytes: new Uint8Array(
        await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer()) });
    }
    at += 46 + nameLen + dv.getUint16(at + 30, true) + dv.getUint16(at + 32, true);
  }
  return found;
}

// ---- the two digit fonts (tools/mkfont.py)

const FONT = { GLYPHS: 17, CW: 49, CH: 56, X0: 7, TOP: 7, SIZES: { 24: [4, 7, 24, 2], 32: [16, 21, 32, 3] } };

function resize(cell, w, h, ow, oh) {
  const cols = FONT_WEIGHTS[w + '>' + ow], rows = FONT_WEIGHTS[h + '>' + oh], ONE = 4194304, HALF = 2097152;
  const clip = v => Math.min(Math.max(Math.floor(v / ONE), 0), 255);
  const wide = cell.map(row => cols.map(([lo, ks]) => clip(ks.reduce((s, k, i) => s + row[lo + i] * k, HALF))));
  return rows.map(([lo, ks]) => Array.from({ length: ow }, (_, x) => clip(ks.reduce((s, k, i) => s + wide[lo + i][x] * k, HALF))));
}

/** rec: the bytes to a glyph's record, 8, or 16 where LVGL was built for large fonts (the iT32s). */
function makeFont(d, src, at, size, rec) {
  const [NUM, DEN, LINE, BASELINE] = FONT.SIZES[size];
  const dv = new DataView(d.buffer, d.byteOffset, d.byteLength), off = a => a - FW.BASE;
  const font = d.slice(off(src), off(src) + 28);
  const lineH = dv.getInt16(off(src) + 8, true), base = dv.getInt16(off(src) + 10, true);
  const dsc = off(dv.getUint32(off(src) + 16, true));
  const bitmapAt = dv.getUint32(dsc, true), gdscAt = dv.getUint32(dsc + 4, true), cmapAt = dv.getUint32(dsc + 8, true);
  const bits = dv.getUint16(dsc + 18, true), cache = dv.getUint32(dsc + 20, true);
  if (bits !== 0x0801 || lineH !== 42 || base !== 4) throw new Error('the big digits are not where they should be');
  const cmap = d.slice(off(cmapAt), off(cmapAt) + 20);
  const ulistAt = dv.getUint32(off(cmapAt) + 8, true), ulist = d.slice(off(ulistAt), off(ulistAt) + 2 * dv.getUint16(off(cmapAt) + 16, true));

  const ow = Math.floor(FONT.CW * NUM / DEN), oh = Math.floor(FONT.CH * NUM / DEN);
  const bitmap = [], gdsc = new DataView(new ArrayBuffer(rec * (FONT.GLYPHS + 1)));
  for (let g = 0; g < FONT.GLYPHS; g++) {
    const r = off(gdscAt) + rec * g, w0 = dv.getUint32(r, true), large = rec === 16;
    const first = large ? w0 : w0 & 0xFFFFF, wide = large ? dv.getUint32(r + 4, true) : w0 >>> 20;
    const bw = large ? dv.getUint16(r + 8, true) : d[r + 4], bh = large ? dv.getUint16(r + 10, true) : d[r + 5];
    const ox = large ? dv.getInt16(r + 12, true) : dv.getInt8(r + 6), oy = large ? dv.getInt16(r + 14, true) : dv.getInt8(r + 7);
    const adv = Math.trunc(wide * NUM / DEN + 0.5);
    let nw = 0, nh = 0, nox = 0, noy = 0, px = [];
    if (bw) {
      const raw = off(bitmapAt) + first, cell = Array.from({ length: FONT.CH }, () => new Array(FONT.CW).fill(0));
      const gx = FONT.X0 + ox, gy = FONT.TOP + lineH - base - oy - bh;
      for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
        const i = y * bw + x, v = (d[raw + (i >> 1)] >> (i & 1 ? 0 : 4)) & 15;
        if (gx + x >= 0 && gx + x < FONT.CW && gy + y >= 0 && gy + y < FONT.CH) cell[gy + y][gx + x] = v * 17;
      }
      const q = resize(cell, FONT.CW, FONT.CH, ow, oh).map(row => row.map(v => Math.floor((v + 8) / 17)));   // back to 16 levels
      const ys = [], xs = [];
      for (let y = 0; y < oh; y++) if (q[y].some(v => v)) ys.push(y);
      for (let x = 0; x < ow; x++) if (q.some(row => row[x])) xs.push(x);
      const left = xs[0], top = ys[0], right = xs[xs.length - 1] + 1, bottom = ys[ys.length - 1] + 1;
      nw = right - left; nh = bottom - top;
      nox = left - Math.floor(FONT.X0 * NUM / DEN);
      noy = Math.floor((FONT.TOP + lineH) * NUM / DEN) - BASELINE - bottom;
      for (let y = top; y < bottom; y++) for (let x = left; x < right; x++) px.push(q[y][x]);
    }
    if (large) {
      gdsc.setUint32(16 * g, bitmap.length, true); gdsc.setUint32(16 * g + 4, adv, true);
      gdsc.setUint16(16 * g + 8, nw, true); gdsc.setUint16(16 * g + 10, nh, true);
      gdsc.setInt16(16 * g + 12, nox, true); gdsc.setInt16(16 * g + 14, noy, true);
    } else {
      gdsc.setUint32(8 * g, (bitmap.length | (adv << 20)) >>> 0, true);
      gdsc.setUint8(8 * g + 4, nw); gdsc.setUint8(8 * g + 5, nh); gdsc.setInt8(8 * g + 6, nox); gdsc.setInt8(8 * g + 7, noy);
    }
    if (px.length & 1) px.push(0);
    for (let i = 0; i < px.length; i += 2) bitmap.push((px[i] << 4) | px[i + 1]);
  }

  const A_DSC = 32, A_CMAP = 56, A_ULIST = 76, A_GDSC = (A_ULIST + ulist.length + 3) & ~3, A_BITMAP = A_GDSC + gdsc.byteLength;
  const out = new Uint8Array((A_BITMAP + bitmap.length + 3) & ~3), o = new DataView(out.buffer);
  out.set(font, 0);                                   // the same glyph routines as every stock font
  o.setInt16(8, LINE, true); o.setInt16(10, BASELINE, true);
  o.setUint32(16, at + A_DSC, true);
  o.setUint32(A_DSC, at + A_BITMAP, true); o.setUint32(A_DSC + 4, at + A_GDSC, true); o.setUint32(A_DSC + 8, at + A_CMAP, true);
  o.setUint32(A_DSC + 12, 0, true); o.setUint16(A_DSC + 16, 0, true); o.setUint16(A_DSC + 18, 0x0801, true);
  o.setUint32(A_DSC + 20, cache, true);
  out.set(cmap, A_CMAP);
  o.setUint32(A_CMAP + 8, at + A_ULIST, true);
  out.set(ulist, A_ULIST);
  out.set(new Uint8Array(gdsc.buffer), A_GDSC);
  out.set(bitmap, A_BITMAP);
  return out;
}

// ---- the patch

/**
 * The patched image for a stock file of model `letter`. Throws unless the result is, by its MD5, the image
 * tools/build.py builds from the same stock file: the one the tests ran on.
 */
function applyPatch(stock, letter) {
  const m = PATCHES[letter];
  if (hex(md5(stock)) !== m.stock) throw new Error('not the stock file of ' + m.name);
  const out = stock.slice();
  const put = (at, bytes) => out.set(bytes, at);
  const f24 = makeFont(stock, m.font42, m.at24, 24, m.glyph), f32 = makeFont(stock, m.font42, m.at32, 32, m.glyph);
  if (((m.at24 + f24.length + 15) & ~15) !== m.at32) throw new Error('the digits came out at another size than the patch expects');
  put(m.at24 - FW.BASE, f24);
  put(m.at32 - FW.BASE, f32);
  for (const [at, b64] of m.writes) put(at, Uint8Array.from(atob(b64), c => c.charCodeAt(0)));
  out.set(md5(out.subarray(0, m.payload)), m.payload);          // the trailer starts with the MD5 of everything before it
  if (hex(md5(out)) !== m.patched) throw new Error('the result is not the tested build; nothing was made');
  return out;
}

/** How many bytes of `b` differ from `a` (same length). */
function countChanged(a, b) {
  let n = 0;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) n++;
  return n;
}
