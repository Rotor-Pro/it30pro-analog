#!/usr/bin/env python3
"""Send a firmware file to a Godox flash in update mode, the way Godox's G3 updater does.

    python3 tools/flash.py FILE            check the file and build every packet; send nothing
    python3 tools/flash.py FILE --send     the same, then write it to the flash and log every answer
    options: --log=PATH (default flash.log), --show (three block headers), --packets (MD5 of all packets)

The installer page (docs/index.html) does the same from a browser; this is for where a browser cannot
(Linux without WebHID, Firefox, Safari) and for looking at what the flash answers.

The packets are byte for byte what G3 V2.0 sends (docs/UPDATE-PROTOCOL.md): one report of 64 zero bytes, the
frames 00 and 02, then per 1024-byte block a header frame (cmd 08: block number, sum of the block) and
16 raw reports. Nothing else is sent: no address, no erase, no "finish". The trailer of the file (MD5,
name) never goes to the flash; it is checked here.

On top of what G3 checks, this refuses a file that is not 0xA8000 or 0xE1000 bytes of payload starting with a
Cortex-M vector table for 0x0800C000, and it keeps every answer of the flash in a log, where G3 looks
at none of them.

Needs the "hidapi" Python package for --send (pip install hidapi). Put the flash into update mode first:
switch it off and hold MENU (iT30 Pro) or SET (iT32, iT32R) while plugging it in. On Linux, tools/70-godox-update.rules must be in
place first (README, "Linux").
"""
import hashlib
import re
import struct
import sys
import time

VID, PID = 0x0483, 0x572B
MAGIC = bytes.fromhex('AA55669977882233')
PAYLOADS = {0xA8000: 'iT30 Pro', 0xE1000: 'iT32 or iT32R'}    # main image + hot-shoe images: 672 or 900 blocks
BLOCK = 1024
LOAD = 0x0800C000
GOOD = {0x00: 0x01, 0x02: 0x03, 0x08: 0x05}   # the answers a transfer that worked has shown; nobody has seen a refusal
ALSO_WRITTEN = {0x09}                  # what other bootloaders answer to a block: an iT30Pro L and an iT32 answered 09, and worked
REPLY_LIMIT = 30.0                     # seconds; G3 gives up after about 5


LINUX_HINT = '''
Linux lets only root open such devices. Allow it for the flash in update mode, once:
  sudo cp tools/70-godox-update.rules /etc/udev/rules.d/
  sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw'''


class Stop(Exception):
    pass


def frame(cmd, data=b''):
    """AA 55 cmd, 57 data bytes, big-endian sum of the first 60 bytes."""
    f = bytearray(64)
    f[0:3] = bytes([0xAA, 0x55, cmd])
    f[3:3 + len(data)] = data
    f[60:64] = sum(f[:60]).to_bytes(4, 'big')
    return bytes(f)


def frame_ok(r):
    return len(r) == 64 and r[:2] == b'\xAA\x55' and int.from_bytes(r[60:64], 'big') == sum(r[:60])


def read_file(path):
    """Return (payload, name) after the checks G3 makes, and ours."""
    raw = open(path, 'rb').read()
    if len(raw) < 26 or raw[-8:] != MAGIC:
        raise Stop('not a Godox firmware file: the closing mark is missing')
    n = struct.unpack('<H', raw[-10:-8])[0]
    cut = len(raw) - (n + 26)
    if cut <= 0:
        raise Stop('the name length in the trailer is wrong')
    payload, md5, name = raw[:cut], raw[cut:cut + 16], raw[cut + 16:cut + 16 + n].split(b'\0')[0].decode()
    if hashlib.md5(payload).digest() != md5:
        raise Stop('the checksum in the file does not match its contents')
    if len(payload) not in PAYLOADS:
        raise Stop('payload is %#x bytes; %s' % (len(payload), ', '.join('an %s image has %#x' % (v, k) for k, v in PAYLOADS.items())))
    sp, reset = struct.unpack('<II', payload[:8])
    if not (0x20000000 < sp <= 0x20020000 and reset & 1 and LOAD < reset < LOAD + len(payload)):
        raise Stop('the image does not start like firmware for %#x (stack %#x, start %#x)' % (LOAD, sp, reset))
    return payload, name


def packets(payload):
    """Every report of the transfer, in order, as (kind, 64 bytes). Kinds: zero, cmd, head, data."""
    out = [('zero', bytes(64)), ('cmd', frame(0x00)), ('cmd', frame(0x02))]
    blocks = len(payload) // BLOCK
    for n in range(blocks):
        blk = payload[n * BLOCK:(n + 1) * BLOCK]
        # G3 builds the header in the buffer that still holds the last raw report it sent
        stale = payload[n * BLOCK - 53:n * BLOCK - 4] if n else bytes(49)
        out.append(('head', frame(0x08, struct.pack('>II', n, sum(blk)) + stale)))
        out += [('data', blk[i:i + 64]) for i in range(0, BLOCK, 64)]
    return out


def fits(name, ident):
    """Whether a file of this name is for the flash that calls itself ident: the whole name, "iT32" is not "iT32R".
    One file may name several flashes in a row: iT30ProSiT30SV480S_V1.07.bin."""
    return re.search(re.escape(ident) + r'(?=_|iT|V\d)', name) is not None


def identify(dev, log):
    dev.write(b'\0' + frame(0xA0))
    t = time.monotonic()
    while time.monotonic() - t < 2:
        r = bytes(dev.read(64, 100))
        if r:
            log('A0', r)
            if frame_ok(r) and r[2] == 0xA1:
                return r[3:35].split(b'\0')[0].decode(errors='replace')
    return None


def wait_reply(dev, log, what):
    t = time.monotonic()
    while time.monotonic() - t < REPLY_LIMIT:
        r = bytes(dev.read(64, 50))
        if not r:
            continue
        log(what, r)
        if frame_ok(r) and r[2] != 0xA1:
            return r
    raise Stop('no answer to %s within %d s' % (what, REPLY_LIMIT))


def send(payload, name, logpath):
    import hid
    found = hid.enumerate(VID, PID)
    if not found:
        raise Stop('no flash in update mode found. If Godox\'s own updater is open, close it: it keeps the flash to itself')
    if len(found) > 1:
        raise Stop('more than one such device is connected; leave only the flash')
    t0 = time.monotonic()
    lf = open(logpath, 'w')
    replies = []

    def log(what, r=None, note=''):
        lf.write('%9.3f  %-10s %s%s\n' % (time.monotonic() - t0, what, r.hex(' ') if r else '', note))
        if r:
            replies.append((time.monotonic() - t0, what, r))

    dev = hid.device()
    try:
        dev.open_path(found[0]['path'])
    except OSError as e:
        raise Stop('the flash could not be opened (%s)%s' % (e, LINUX_HINT if sys.platform.startswith('linux') else ''))
    try:
        ident = identify(dev, log)
        if not ident:
            raise Stop('the flash does not say which model it is')
        if not fits(name, ident):
            raise Stop('the flash is an %s, the file is for %s' % (ident, name))
        print('flash: %s   file: %s' % (ident, name))
        while dev.read(64, 20):
            pass
        plan = packets(payload)
        blocks, done, odd, last, heard = len(payload) // BLOCK, 0, 0, time.monotonic(), {}
        for i, (kind, p) in enumerate(plan):
            if dev.write(b'\0' + p) < 0:
                raise Stop('writing to the flash failed at packet %d (%s): %s' % (i, kind, dev.error()))
            if kind == 'zero':
                time.sleep(0.02)
            elif kind == 'cmd':
                r = wait_reply(dev, log, 'cmd %02X' % p[2])
                if p[2] == 0x00 and r[2] != GOOD[0x00]:
                    raise Stop('the flash answered the start with %02X, not 01; nothing was changed' % r[2])
                odd += r[2] != GOOD[p[2]]
                heard[r[2]] = heard.get(r[2], 0) + 1
                print('cmd %02X answered after %.2f s: %s' % (p[2], time.monotonic() - last, r[:12].hex(' ')))
                last = time.monotonic()
            elif kind == 'data' and (i - 3) % 17 == 16:
                r = wait_reply(dev, log, 'block %d' % done)
                odd += r[2] != GOOD[0x08] and r[2] not in ALSO_WRITTEN
                heard[r[2]] = heard.get(r[2], 0) + 1
                done += 1
                if done % 56 == 0 or done == 1:
                    print('block %3d of %d   %.1f s' % (done, blocks, time.monotonic() - t0), flush=True)
        log('end', note='all %d blocks answered' % done)
        print('sent: %d blocks in %.1f s' % (done, time.monotonic() - t0))
        print('the flash confirmed every part' if not odd else
              'WARNING: %d answers are not the ones a good transfer gives. The flash said: %s (a good transfer: 01 x 1, 03 x 1, 05 or 09 x %d).\n'
              'If every block got the same answer, switch the flash on and look whether Device Info shows the new version. Please report that line.'
              % (odd, ', '.join('%02X x %d' % kv for kv in sorted(heard.items())), blocks))
    finally:
        dev.close()
        lf.close()
    return replies


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit(__doc__)
    try:
        payload, name = read_file(args[0])
        plan = packets(payload)
        print('%s: %s, %d blocks, %d packets, md5 of the file %s' % (
            args[0].split('/')[-1], name, len(payload) // BLOCK, len(plan),
            hashlib.md5(open(args[0], 'rb').read()).hexdigest()))
        if '--show' in sys.argv:
            for n in (0, 1, len(payload) // BLOCK - 1):
                h = plan[3 + 17 * n][1]
                print('  header %3d  %s … %s' % (n, h[:14].hex(' '), h[60:].hex(' ')))
        if '--packets' in sys.argv:
            print('  all packets: md5 ' + hashlib.md5(b''.join(p for _, p in plan)).hexdigest())
        if '--send' not in sys.argv:
            print('checked only; nothing sent')
            return
        log = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--log=')), 'flash.log')
        replies = send(payload, name, log)
        kinds = {}
        for t, what, r in replies:
            if what.startswith('block'):
                kinds.setdefault(r[:3].hex(' '), []).append(what)
        for k, v in kinds.items():
            print('  block answers starting %s: %d' % (k, len(v)) + ('' if len(kinds) == 1 else '  first: ' + v[0]))
        print('log: ' + log)
    except Stop as e:
        sys.exit('STOPPED: %s' % e)


if __name__ == '__main__':
    main()
