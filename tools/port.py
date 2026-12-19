#!/usr/bin/env python3
"""Carry addresses from one firmware to another by matching code: between the iT30 Pro models, and on to the iT32s.

The C / N / S / F / O / L images are builds of one source tree: the same
functions, moved, with the camera protocol exchanged. This disassembles both
images, lines up stretches of instructions that are equal once addresses are
masked out, and lets every lined-up instruction vote: the routine called here
is the routine called there, the variable read here is the variable read there.

  python3 tools/port.py REF.bin OTHER.bin 0x0803B7E4 0x2000053E ...

As a module: Port(ref, other).find(address) -> Counter of candidates.
"""
import collections, struct, sys
import capstone
from capstone import arm

BASE = 0x0800C000


class Image:
    """The instruction stream of an image: address, masked text, and what it refers to."""

    def __init__(self, path):
        self.d = open(path, 'rb').read()
        self.end = self.code_end()
        self.sweep()

    def word(self, a):
        return struct.unpack_from('<I', self.d, a - BASE)[0]

    def code_end(self):
        # the region table the start-up code walks lies behind the last constant; code never does
        e = 0xA0000
        while self.d[e - 1] == 0xFF:
            e -= 1
        return e

    def sweep(self):
        md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
        md.detail = True
        pool, out, pos = set(), [], 0x188
        regs = {}
        d, end = self.d, self.end
        while pos < end - 4:
            if pos in pool or pos & ~3 in pool:
                pos = (pos & ~3) + 4
                regs = {}
                continue
            ins = next(md.disasm(d[pos:pos + 4], BASE + pos, 1), None)
            if ins is None:
                pos += 2
                regs = {}
                continue
            a, ops, m = ins.address, ins.operands, ins.mnemonic
            text, refs = m + ' ' + ins.op_str, []
            written = ins.regs_access()[1]
            new = {}
            if ops and ops[0].type == arm.ARM_OP_IMM and (m[0] == 'b' or m in ('blx',)) and m not in ('bkpt', 'bic', 'bfi', 'bfc'):
                t = ops[0].imm & 0xFFFFFFFF
                text = m + ' @'
                if m.startswith('bl') and m not in ('blt', 'blo', 'bls', 'ble'):
                    refs.append(('call', t))
                elif m.startswith('b.w') or m == 'b.w':
                    refs.append(('jump', t))
            elif m in ('cbz', 'cbnz'):
                text = m + ' ' + ins.reg_name(ops[0].reg) + ' @'
            elif len(ops) > 1 and ops[-1].type == arm.ARM_OP_MEM and ops[-1].mem.base == arm.ARM_REG_PC:
                lit = ((a + 4) & ~3) + ops[-1].mem.disp
                text = m + ' ' + ins.op_str.split(',')[0] + ' =@'
                if 0 <= lit - BASE < end - 4 and m.startswith('ldr') and m not in ('ldrb', 'ldrh'):
                    pool.add(lit - BASE)
                    v = self.word(lit)
                    refs.append(('lit', v))
                    new[ops[0].reg] = v
            elif m.startswith('adr') or (m.startswith('add') and 'pc' in ins.op_str):
                text = m + ' adr'
                if ops[-1].type == arm.ARM_OP_IMM:
                    refs.append(('adr', ((a + 4) & ~3) + ops[-1].imm))
            else:
                for o in ops:
                    if o.type == arm.ARM_OP_MEM and o.mem.base in regs and not o.mem.index:
                        refs.append(('mem', (regs[o.mem.base] + o.mem.disp) & 0xFFFFFFFF))
                if m.startswith('mov') and len(ops) == 2 and ops[1].type == arm.ARM_OP_REG and ops[1].reg in regs:
                    new[ops[0].reg] = regs[ops[1].reg]
                if m in ('adds', 'add', 'add.w', 'sub.w', 'subs') and ops[-1].type == arm.ARM_OP_IMM and len(ops) >= 2:
                    src = ops[-2].reg if ops[-2].type == arm.ARM_OP_REG else 0
                    if src in regs:
                        v = (regs[src] + (ops[-1].imm if m[0] == 'a' else -ops[-1].imm)) & 0xFFFFFFFF
                        new[ops[0].reg] = v
                        refs.append(('sum', v))
            out.append((a, text, refs, ins.size))
            for r in written:
                regs.pop(r, None)
            if refs and refs[0][0] == 'call':
                for r in (arm.ARM_REG_R0, arm.ARM_REG_R1, arm.ARM_REG_R2, arm.ARM_REG_R3, arm.ARM_REG_R12):
                    regs.pop(r, None)
            regs.update(new)
            if m.startswith('push') or (m.startswith('stmdb') and 'sp!' in text):
                regs = {}
            pos += ins.size
        self.ins = out
        self.index = {x[0]: i for i, x in enumerate(out)}


class Port:
    GRAM = 10

    def __init__(self, ref, other):
        self.r = ref if isinstance(ref, Image) else Image(ref)
        self.o = other if isinstance(other, Image) else Image(other)
        self.line_up()

    def line_up(self):
        def grams(img):
            t = [x[1] for x in img.ins]
            c = collections.defaultdict(list)
            for i in range(len(t) - self.GRAM):
                c[hash(tuple(t[i:i + self.GRAM]))].append(i)
            return t, c
        rt, rc = grams(self.r)
        ot, oc = grams(self.o)
        pair = {}
        for h, l in rc.items():
            if len(l) == 1 and len(oc.get(h, ())) == 1:
                i, j = l[0], oc[h][0]
                if rt[i:i + self.GRAM] == ot[j:j + self.GRAM]:
                    for k in range(self.GRAM):
                        pair.setdefault(i + k, j + k)
        # grow each stretch while the masked text stays equal
        for step in (1, -1):
            for i in sorted(pair, reverse=step < 0):
                j = pair[i]
                while True:
                    i, j = i + step, j + step
                    if i in pair or not (0 <= i < len(rt) and 0 <= j < len(ot)) or rt[i] != ot[j]:
                        break
                    pair[i] = j
        self.pair = pair
        self.votes = collections.defaultdict(collections.Counter)
        self.where = collections.defaultdict(list)
        for i, j in pair.items():
            a, b = self.r.ins[i], self.o.ins[j]
            self.votes[a[0]][b[0]] += 1
            for (k1, v1), (k2, v2) in zip(a[2], b[2]):
                if k1 == k2:
                    self.votes[v1][v2] += 4
                    self.where[v1].append((a[0], b[0]))

    def find(self, address):
        return self.votes.get(address, collections.Counter())


if __name__ == '__main__':
    p = Port(sys.argv[1], sys.argv[2])
    print('%d of %d instructions lined up' % (len(p.pair), len(p.r.ins)))
    for x in sys.argv[3:]:
        a = int(x, 0)
        print('%08x ->' % a, ', '.join('%08x (%d)' % v for v in p.find(a).most_common(4)) or 'nothing')
