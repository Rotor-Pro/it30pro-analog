// Send a firmware image to a Godox flash in update mode, the way Godox's own updater (G3 V2.0) does.
// docs/UPDATE-PROTOCOL.md describes the protocol; tools/flash.py is the same thing in Python.
//
// The flash is a USB HID device (0483:572B, "Godox_IAP") with 64-byte reports. A frame is
//   AA 55 <command> <57 data bytes> <sum of those 60 bytes, 32 bit, big-endian>
// and a transfer is: 64 zero bytes; frame 00; frame 02 (the flash erases, about 2 s); then per 1024-byte
// block a frame 08 (block number, sum of the block) and the block itself as 16 plain reports. The flash
// answers 00, 02 and every block with a frame. Nothing else is sent: no address, no "finish".
//
// g3Send() works on any `io` with write(bytes), read(ms) and close(), so test/installer.html can run it
// against a simulated flash. g3Connect() makes that `io` from WebHID.
'use strict';

const G3 = { VID: 0x0483, PID: 0x572B, BLOCK: 1024, PAYLOADS: [0xA8000, 0xE1000], LIMIT: 30000,
  STARTED: 0x01, ERASED: 0x03, WRITTEN: 0x05,          // the answers a transfer that worked has shown; nobody has seen a refusal
  ALSO_WRITTEN: [0x09] };                              // what other bootloaders answer to a block: an iT30Pro L and an iT32 answered 09, and worked

/** Whether a browser's user agent is one of a Linux computer. Everything the page says about Linux hangs on this. */
const onLinux = ua => /Linux/.test(ua) && !/Android|CrOS|Windows|Macintosh/.test(ua);

// Linux gives /dev/hidraw* to root alone. This udev rule (tools/70-godox-update.rules) gives the flash in update mode
// to whoever is logged in at the computer. Its number must be below 73, where udev hands out "uaccess".
const LINUX_RULE = 'KERNEL=="hidraw*", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="572b", TAG+="uaccess"';
const LINUX_FILE = '/etc/udev/rules.d/70-godox-update.rules';
const LINUX_COMMAND = `echo '${LINUX_RULE}' | sudo tee ${LINUX_FILE} && sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw`;

class G3Error extends Error {
  /** done: blocks the flash has answered; erased: whether the old firmware is already gone. */
  constructor(message, done, erased) { super(message); this.done = done; this.erased = erased; }
}

function g3Frame(cmd, data) {
  const f = new Uint8Array(64);
  f[0] = 0xAA; f[1] = 0x55; f[2] = cmd;
  if (data) f.set(data, 3);
  let sum = 0;
  for (let i = 0; i < 60; i++) sum += f[i];
  new DataView(f.buffer).setUint32(60, sum, false);
  return f;
}

function g3FrameOk(r) {
  if (!r || r.length !== 64 || r[0] !== 0xAA || r[1] !== 0x55) return false;
  let sum = 0;
  for (let i = 0; i < 60; i++) sum += r[i];
  return new DataView(r.buffer, r.byteOffset, 64).getUint32(60, false) === sum;
}

/** The header frame of block n. Its spare bytes are what G3 leaves there: the end of the block before. */
function g3Header(payload, n) {
  const at = n * G3.BLOCK, data = new Uint8Array(57), dv = new DataView(data.buffer);
  let sum = 0;
  for (let i = 0; i < G3.BLOCK; i++) sum += payload[at + i];
  dv.setUint32(0, n, false);
  dv.setUint32(4, sum, false);
  if (n) data.set(payload.subarray(at - 53, at - 4), 8);
  return g3Frame(0x08, data);
}

/** Refuses anything that is not an iT30 Pro or iT32 image: 0xA8000 or 0xE1000 bytes that start like firmware for 0x0800C000. */
function g3Payload(file) {
  const t = readTrailer(file);
  if (!t) throw new G3Error('not a Godox firmware file', 0, false);
  const dv = new DataView(file.buffer, file.byteOffset, file.byteLength), sp = dv.getUint32(0, true), start = dv.getUint32(4, true);
  if (!G3.PAYLOADS.includes(t.payload) || !(sp > 0x20000000 && sp <= 0x20020000) || !(start & 1) || !(start > 0x0800C000 && start < 0x0800C000 + t.payload))
    throw new G3Error('not an iT30 Pro or iT32 firmware image', 0, false);
  return { payload: file.subarray(0, t.payload), name: t.name };
}

async function g3Reply(io, limit) {
  const end = Date.now() + limit;
  for (;;) {
    const left = end - Date.now();
    if (left <= 0) return null;
    const r = await io.read(left);
    if (g3FrameOk(r) && r[2] !== 0xA1) return r;
  }
}

/**
 * Whether a firmware file, by the name in its trailer, is for the flash that calls itself `id`. The whole name has to fit:
 * "iT32" is not "iT32R". One file may name several flashes in a row: iT30ProSiT30SV480S_V1.07.bin.
 */
function g3Fits(name, id) {
  if (!id) return false;
  for (let at = name.indexOf(id); at >= 0; at = name.indexOf(id, at + 1))
    if (/^(_|iT|V\d)/.test(name.slice(at + id.length))) return true;
  return false;
}

/** Ask the flash which model it is ("iT30ProF"); null if it does not say. Writes nothing to its memory. */
async function g3Identify(io) {
  while (await io.read(20));                     // whatever was waiting
  await io.write(g3Frame(0xA0));
  const end = Date.now() + 2000;
  while (Date.now() < end) {
    const r = await io.read(end - Date.now());
    if (g3FrameOk(r) && r[2] === 0xA1) {
      let id = '';
      for (let i = 3; i < 35 && r[i]; i++) id += String.fromCharCode(r[i]);
      return id;
    }
  }
  return null;
}

/**
 * Write `file` (a whole firmware file, trailer included) to the flash. progress('start' | 'erase' | 'write', done, blocks).
 * Returns { blocks, odd, heard }: odd lists the steps the flash did not answer as it does when all is well (-1 = the
 * erase, else the block), heard the answer to each of them as [step, code]. G3 looks at none of this. Before the erase
 * an odd answer ends it: nothing is lost yet.
 */
async function g3Send(io, file, progress, limit) {
  limit = limit || G3.LIMIT;
  const { payload } = g3Payload(file), blocks = payload.length / G3.BLOCK, odd = [], heard = [];
  const hear = (step, code, good) => { if (code !== good) { odd.push(step); heard.push([step, code]); } };
  let done = 0, erased = false, r = null;
  try {
    while (await io.read(20));
    progress('start', 0, blocks);
    await io.write(new Uint8Array(64));
    await new Promise(r => setTimeout(r, 20));
    await io.write(g3Frame(0x00));
    r = await g3Reply(io, limit);
    if (!r) throw new G3Error('the flash did not answer', 0, false);
    if (r[2] !== G3.STARTED) throw new G3Error('the flash gave an answer this page does not know: ' + r[2], 0, false);
    progress('erase', 0, blocks);
    erased = true;
    await io.write(g3Frame(0x02));
    r = await g3Reply(io, limit);
    if (!r) throw new G3Error('the flash did not answer after clearing', 0, true);
    hear(-1, r[2], G3.ERASED);
    for (let n = 0; n < blocks; n++) {
      await io.write(g3Header(payload, n));
      for (let i = 0; i < G3.BLOCK; i += 64) await io.write(payload.subarray(n * G3.BLOCK + i, n * G3.BLOCK + i + 64));
      r = await g3Reply(io, limit);
      if (!r) throw new G3Error('the flash stopped answering', done, true);
      hear(n, G3.ALSO_WRITTEN.includes(r[2]) ? G3.WRITTEN : r[2], G3.WRITTEN);
      done = n + 1;
      progress('write', done, blocks);
    }
    return { blocks, odd, heard };
  } catch (e) {
    throw Object.assign(e instanceof G3Error ? e : new G3Error(e.message || String(e), done, erased), { blocks });
  }
}

const g3Code = c => c.toString(16).padStart(2, '0').toUpperCase();

/** The answers this page does not know, counted: "09 × 672". This is the line to report. */
function g3Said(result) {
  const n = {};
  for (const [, c] of result.heard) n[g3Code(c)] = (n[g3Code(c)] || 0) + 1;
  return Object.keys(n).sort().map(k => `${k} × ${n[k]}`).join(', ');
}

/** If the flash gave every block one and the same unknown answer, that answer ("09"): its way of saying yes, or of saying no. Else null. */
function g3OneAnswer(result) {
  const b = result.heard.filter(h => h[0] >= 0);
  return b.length === result.blocks && b.every(h => h[1] === b[0][1]) ? g3Code(b[0][1]) : null;
}

/** Let the reader pick the flash (must run in a click), open it, and return an `io`; null if none was picked. */
async function g3Connect() {
  const picked = await navigator.hid.requestDevice({ filters: [{ vendorId: G3.VID, productId: G3.PID }] });
  if (!picked.length) return null;
  const dev = picked[0], queue = [], waiting = [];
  if (!dev.opened) await dev.open();
  dev.oninputreport = e => {
    const r = new Uint8Array(e.data.buffer.slice(e.data.byteOffset, e.data.byteOffset + e.data.byteLength));
    if (waiting.length) waiting.shift()(r); else queue.push(r);
  };
  return {
    write: bytes => dev.sendReport(0, bytes),
    read: ms => queue.length ? Promise.resolve(queue.shift()) : new Promise(resolve => {
      const got = r => { clearTimeout(timer); resolve(r); };
      const timer = setTimeout(() => { waiting.splice(waiting.indexOf(got), 1); resolve(null); }, ms);
      waiting.push(got);
    }),
    close: () => { dev.oninputreport = null; return dev.close(); },
  };
}
