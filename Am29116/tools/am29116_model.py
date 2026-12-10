#!/usr/bin/env python3
"""Instruction-level reference model of the Am29116, for checking the RTL.

Written from the Rev E datasheet tables (pages 10-26) independently of the
RTL: it decodes with lookup tables keyed by the datasheet's field codes and
executes each instruction class directly from its "Y bus and status" table.
Decisions where the datasheet is unclear follow docs/datasheet-notes.md.

Usage:
    am29116_model.py selftest
    am29116_model.py gen CYCLES SEED > stim.txt
    am29116_model.py sweep SEED > stim.txt      (all 65536 instruction words)
    am29116_model.py check stim.txt trace.txt

Stimulus lines (hex): I IEN_n SRE_n DLE OEy_n OEt Yin Tin
Trace lines (hex), one per cycle, written by tb/tb_am29116.v:
    Yout CT Tout ACC STATUS DLATCH RAM0 .. RAM31
Yout, CT and Tout are sampled before the rising edge; the rest after it.
"""
import random
import sys

W = 0xFFFF

# ------------------------------------------------------------------ decoding
# Each table maps a field code to operands, in the datasheet's own terms:
# 'RAM', 'ACC', 'D', 'I', '0', 'D0E', 'DSE' for sources, and 'RAM', 'ACC',
# 'Y', 'ST', 'ACCST' for destinations.

SO_OPS = {0b1100: 'MOVE', 0b1101: 'COMP', 0b1110: 'INC', 0b1111: 'NEG'}
SOR = {0b0000: ('RAM', 'ACC'), 0b0010: ('RAM', 'Y'), 0b0011: ('RAM', 'ST'),
       0b0100: ('ACC', 'RAM'), 0b0110: ('D', 'RAM'), 0b0111: ('I', 'RAM'),
       0b1000: ('0', 'RAM'), 0b1001: ('D0E', 'RAM'), 0b1010: ('DSE', 'RAM'),
       0b1011: ('RAM', 'RAM')}
SONR_SRC = {0b0100: 'ACC', 0b0110: 'D', 0b0111: 'I', 0b1000: '0',
            0b1001: 'D0E', 0b1010: 'DSE'}
NR4 = {0b00000: 'Y', 0b00001: 'ACC', 0b00100: 'ST', 0b00101: 'ACCST'}
NR2 = {0b00000: 'Y', 0b00001: 'ACC'}

TO_OPS = ['SUBR', 'SUBRC', 'SUBS', 'SUBSC', 'ADD', 'ADDC',
          'AND', 'NAND', 'EXOR', 'NOR', 'OR', 'EXNOR']
TOR1 = {0b0000: ('RAM', 'ACC', 'ACC'), 0b0010: ('RAM', 'I', 'ACC'),
        0b0011: ('D', 'RAM', 'ACC'), 0b1000: ('RAM', 'ACC', 'Y'),
        0b1010: ('RAM', 'I', 'Y'), 0b1011: ('D', 'RAM', 'Y'),
        0b1100: ('RAM', 'ACC', 'RAM'), 0b1110: ('RAM', 'I', 'RAM'),
        0b1111: ('D', 'RAM', 'RAM')}
TO_RS = {0b0001: ('D', 'ACC'), 0b0010: ('ACC', 'I'), 0b0101: ('D', 'I')}  # TOR2, TONR

SH_OPS = {0b0000: ('UP', '0'), 0b0001: ('UP', '1'), 0b0010: ('UP', 'LINK'),
          0b0100: ('DN', '0'), 0b0101: ('DN', '1'), 0b0110: ('DN', 'LINK'),
          0b0111: ('DN', 'QC'), 0b1000: ('DN', 'NXV')}
SHFTR = {0b0110: 'RAM', 0b0111: 'D'}
SHFTNR = {0b0110: 'ACC', 0b0111: 'D'}

ROTR1 = {0b1100: 'ACC', 0b1110: 'Y', 0b1111: 'RAM'}          # source RAM
ROTR2 = {0b0000: 'ACC', 0b0001: 'D'}                          # destination RAM
ROTNR = {0b11000: ('D', 'Y'), 0b11001: ('D', 'ACC'),
         0b11100: ('ACC', 'Y'), 0b11101: ('ACC', 'ACC')}

BOR1 = {0b1101: ('SET', 'RAM'), 0b1110: ('RST', 'RAM'), 0b1111: ('TST', 'Y')}
BOR2 = {0b1100: 'LD', 0b1101: 'LDC', 0b1110: 'A2N', 0b1111: 'S2N'}
BONR = {0b00000: ('TST', 'ACC', 'Y'), 0b00001: ('RST', 'ACC', 'ACC'),
        0b00010: ('SET', 'ACC', 'ACC'), 0b00100: ('A2N', 'ACC', 'ACC'),
        0b00101: ('S2N', 'ACC', 'ACC'), 0b00110: ('LD', '0', 'ACC'),
        0b00111: ('LDC', '0', 'ACC'),
        0b10000: ('TST', 'D', 'Y'), 0b10001: ('RST', 'D', 'Y'),
        0b10010: ('SET', 'D', 'Y'), 0b10100: ('A2N', 'D', 'Y'),
        0b10101: ('S2N', 'D', 'Y'), 0b10110: ('LD', '0', 'Y'),
        0b10111: ('LDC', '0', 'Y')}

ROTM = {0b0111: ('D', 'ACC', 'I'), 0b1000: ('D', 'ACC', 'RAM'),
        0b1001: ('D', 'RAM', 'I'), 0b1010: ('D', 'RAM', 'ACC'),
        0b1100: ('ACC', 'RAM', 'I'), 0b1110: ('RAM', 'ACC', 'I')}   # U, R/dest, mask
ROTC = {0b0010: ('D', 'ACC', 'I'), 0b0011: ('D', 'RAM', 'I'),
        0b0100: ('D', 'RAM', 'ACC'), 0b0101: ('RAM', 'ACC', 'I')}   # U, R, mask

PR_MASK = {0b1000: 'ACC', 0b1010: '0', 0b1011: 'I'}
PRT1_DEST = {0b1000: 'ACC', 0b1010: 'Y', 0b1011: 'RAM'}
PRT1_SRC = {0b0111: 'ACC', 0b1001: 'D'}
PRT2_DEST = {0b0000: 'ACC', 0b0010: 'Y'}
PRT3_SRC = {0b0011: 'RAM', 0b0100: 'ACC', 0b0110: 'D'}
PRTNR_SRC = {0b0100: 'ACC', 0b0110: 'D'}

ST_GROUP = {0b00011: 0x0F, 0b00101: 0x10, 0b00110: 0x20, 0b01001: 0x40, 0b01010: 0x80}
TEST_CODES = {c << 1 for c in range(12)}


def decode(i):
    """Return a tuple describing instruction word i, or None if undefined."""
    bw, q = i >> 15, (i >> 13) & 3
    a, b, c = (i >> 9) & 15, (i >> 5) & 15, i & 31
    if q == 0:
        if b in ROTR1:
            return ('ROT', 'RAM', ROTR1[b])
        if a in TOR1 and b < 12:
            return ('TO', TO_OPS[b]) + TOR1[a]
    elif q == 1:
        if b in ROTR2:
            return ('ROT', ROTR2[b], 'RAM')
        if b in ROTC:
            return ('ROTC',) + ROTC[b]
        if b in ROTM:
            return ('ROTM',) + ROTM[b]
    elif q == 2:
        if b in BOR2:
            return ('BIT', BOR2[b], 'RAM', 'RAM')
        if a in SO_OPS and b in SOR:
            return ('SO', SO_OPS[a]) + SOR[b]
        if a in TO_RS and b < 12:
            return ('TO', TO_OPS[b]) + TO_RS[a] + ('RAM',)
        if a == 0b0110 and b == 0b0011 and bw:
            return ('CRC', 'F')
        if a == 0b0110 and b == 0b1001 and bw:
            return ('CRC', 'R')
        if a == 0b0111 and b == 0b1010:
            return ('SVST', 'RAM')
        if a in SHFTR and b in SH_OPS:
            return ('SH',) + SH_OPS[b] + (SHFTR[a], 'RAM')
        if a in PRT1_DEST and b in PRT1_SRC:
            return ('PRIO', PRT1_SRC[b], 'RAM', PRT1_DEST[a])
        if a in PR_MASK and b in PRT2_DEST:
            return ('PRIO', 'RAM', PR_MASK[a], PRT2_DEST[b])
        if a in PR_MASK and b in PRT3_SRC:
            return ('PRIO', PRT3_SRC[b], PR_MASK[a], 'RAM')
    else:
        if b in BOR1:
            op, dest = BOR1[b]
            return ('BIT', op, 'RAM', dest)
        if b == 0b1100:
            if c in ROTNR:
                return ('ROT',) + ROTNR[c]
            if c in BONR:
                return ('BIT',) + BONR[c]
            return None
        if a in SO_OPS and b in SONR_SRC and c in NR4:
            return ('SO', SO_OPS[a], SONR_SRC[b], NR4[c])
        if a in TO_RS and b < 12 and c in NR4:
            return ('TO', TO_OPS[b]) + TO_RS[a] + (NR4[c],)
        if a == 0b0111 and b == 0b1010 and c in NR2:
            return ('SVST', NR2[c])
        if a in SHFTNR and b in SH_OPS and c in NR2:
            return ('SH',) + SH_OPS[b] + (SHFTNR[a], NR2[c])
        if b == 0b1010 and not bw:
            if a == 0b1000 and c == 0:
                return ('NOOP',)
            if a == 0b1001 and c in TEST_CODES:
                return ('TEST',)
            if a == 0b1010 and c in ST_GROUP:
                return ('RSTST', ST_GROUP[c])
            if a == 0b1011 and c in ST_GROUP:
                return ('SETST', ST_GROUP[c])
        if a in PR_MASK and b in PRTNR_SRC and c in NR2:
            return ('PRIO', PRTNR_SRC[b], PR_MASK[a], NR2[c])
    return None


DECODE = [decode(i) for i in range(1 << 16)]


def is_immediate(sem):
    return sem is not None and 'I' in sem[1:]


# ------------------------------------------------------------------ helpers
def rotate(v, n, byte):
    """Rotate up by n. Byte mode rotates bits 7-0 by n mod 8; bits 15-8 pass."""
    if byte:
        k = n % 8
        lo = v & 0xFF
        return (v & 0xFF00) | (((lo << k) | (lo >> (8 - k))) & 0xFF)
    return ((v << n) | (v >> (16 - n))) & W if n else v


def condition(st, sel):
    z, c, n, ovr = st & 1, (st >> 1) & 1, (st >> 2) & 1, (st >> 3) & 1
    link, f1, f2, f3 = (st >> 4) & 1, (st >> 5) & 1, (st >> 6) & 1, (st >> 7) & 1
    return [(n ^ ovr) | z, n ^ ovr, z, ovr, 0, c, z | (1 - c), n,
            link, f1, f2, f3, 0, 0, 0, 0][sel]


# ------------------------------------------------------------------ the chip
class Am29116:
    def __init__(self):
        self.ram = [0] * 32
        self.acc = 0
        self.st = 0
        self.dheld = 0
        self.phase2 = False
        self.held = 0

    def step(self, i_pins, ien_n, sre_n, dle, oey_n, oet, yin, tin, actual_y=None):
        """One clock cycle. Returns (y or None if undefined, ct, tout).

        actual_y is the RTL's Y output, used only where the model's Y is
        undefined and the chip captures its own Y into the data latch.
        """
        instr = self.held if self.phase2 else i_pins
        sem = DECODE[instr]
        byte = not (instr >> 15)
        w = 8 if byte else 16
        wm = (1 << w) - 1
        addr, n = instr & 31, (instr >> 9) & 15
        st = self.st
        qc, qlink = (st >> 1) & 1, (st >> 4) & 1
        d = yin if (dle and oey_n) else self.dheld
        imm = is_immediate(sem)
        first_imm_cycle = imm and not self.phase2

        def src(name):
            return {'RAM': self.ram[addr], 'ACC': self.acc, 'D': d, 'I': i_pins,
                    '0': 0, 'D0E': d & 0xFF,
                    'DSE': (d & 0xFF) | (0xFF00 if d & 0x80 else 0)}[name]

        def nz(v):
            return {'N': (v >> (w - 1)) & 1, 'Z': int((v & wm) == 0)}

        def logic(v):
            v &= W
            return v, dict(nz(v), C=0, OVR=0)

        def add(a, b, cin):
            y = (a + b + cin) & W
            cout = (((a & wm) + (b & wm) + cin) >> w) & 1
            cmsb = (((a & (wm >> 1)) + (b & (wm >> 1)) + cin) >> (w - 1)) & 1
            return y, dict(nz(y), C=cout, OVR=cout ^ cmsb)

        y, flags, link, dest = None, None, None, None
        st_set = st_clr = 0
        kind = sem[0] if sem else None

        if kind == 'SO':
            _, op, s, dest = sem
            v = src(s)
            y, flags = {'MOVE': lambda: logic(v), 'COMP': lambda: logic(~v),
                        'INC': lambda: add(v, 0, 1),
                        'NEG': lambda: add(0, ~v & W, 1)}[op]()
        elif kind == 'TO':
            _, op, rn, sn, dest = sem
            r, s = src(rn), src(sn)
            y, flags = {
                'SUBR': lambda: add(s, ~r & W, 1), 'SUBRC': lambda: add(s, ~r & W, qc),
                'SUBS': lambda: add(r, ~s & W, 1), 'SUBSC': lambda: add(r, ~s & W, qc),
                'ADD': lambda: add(r, s, 0), 'ADDC': lambda: add(r, s, qc),
                'AND': lambda: logic(r & s), 'NAND': lambda: logic(~(r & s)),
                'EXOR': lambda: logic(r ^ s), 'NOR': lambda: logic(~(r | s)),
                'OR': lambda: logic(r | s), 'EXNOR': lambda: logic(~(r ^ s))}[op]()
        elif kind == 'SH':
            _, direction, fill_name, s, dest = sem
            u = src(s)
            fill = {'0': 0, '1': 1, 'LINK': qlink, 'QC': qc,
                    'NXV': ((st >> 2) ^ (st >> 3)) & 1}[fill_name]
            bit = lambda k: (u >> k) & 1
            if not byte and direction == 'UP':
                y, link = ((u << 1) | fill) & W, bit(15)
            elif not byte:
                y, link = (u >> 1) | (fill << 15), bit(0)
            elif direction == 'UP':
                # Y0 <- fill, Yi <- SRC(i-1) i=1..7, Y8 <- SRC7, Yi <- SRC(i-9) i=9..15
                lo = ((u << 1) | fill) & 0xFF
                y, link = lo | (bit(7) << 8) | ((u & 0x7F) << 9), bit(7)
            else:
                # Yi <- SRC(i+1) i=0..6, Yi <- SRC(i-7) i=8..14, Y7, Y15 <- fill
                lo = ((u & 0xFF) >> 1) | (fill << 7)
                y, link = lo | (lo << 8), bit(0)
            flags = dict(nz(y), C=0, OVR=0)
        elif kind == 'ROT':
            _, s, dest = sem
            y = rotate(src(s), n, byte)
            flags = dict(nz(y), C=0, OVR=0)
        elif kind == 'BIT':
            _, op, s, dest = sem
            v, p = src(s), 1 << n
            if op == 'SET':
                y, flags = (v | p) & W, dict(nz(v | p), C=0, OVR=0, Z=0)
            elif op == 'RST':
                y, flags = logic(v & ~p)
            elif op == 'TST':
                y, flags = logic(v & p)
            elif op == 'LD':
                y, flags = p, dict(nz(p), C=0, OVR=0, Z=0)
            elif op == 'LDC':
                y, flags = ~p & W, dict(nz(~p & W), C=0, OVR=0, Z=0)
            elif op == 'A2N':
                y, flags = add(v, p, 0)
            else:
                y, flags = add(v, ~p & W, 1)
        elif kind == 'ROTM':
            _, un, rn, sn = sem
            m = src(sn)
            y, flags = logic((src(rn) & ~m) | (rotate(src(un), n, byte) & m))
            dest = rn
        elif kind == 'ROTC':
            _, un, rn, sn = sem
            y, flags = logic((src(rn) ^ rotate(src(un), n, byte)) & ~src(sn))
            dest = 'Y'
        elif kind == 'PRIO':
            _, rn, sn, dest = sem
            v = src(rn) & ~src(sn) & wm
            y = 0 if v == 0 else w - (v.bit_length() - 1)
            flags = dict(nz(y), C=0, OVR=0)
        elif kind == 'CRC':
            r, poly = self.ram[addr], self.acc
            if sem[1] == 'F':
                link = r >> 15
                y = ((r << 1) & W) ^ (poly if qlink ^ link else 0)
            else:
                link = r & 1
                y = (r >> 1) ^ (poly if qlink ^ link else 0)
            flags, dest = dict(nz(y), C=0, OVR=0), 'RAM'
        elif kind == 'SVST':
            y, dest = st, sem[1]
        elif kind == 'SETST':
            y, st_set = W, sem[1]
        elif kind == 'RSTST':
            y, st_clr = 0, sem[1]
        # NOOP, TEST and undefined instructions: Y undefined, nothing changes.

        y_defined = y is not None and not first_imm_cycle
        test_sel = kind == 'TEST' and not ien_n and not self.phase2
        sel = (instr >> 1) & 15 if test_sel else (st & 15 if oet else tin)
        out = (y if y_defined else None, condition(st, sel), st & 15)

        # ---- rising edge
        commit = sem is not None and not ien_n and not first_imm_cycle
        y_bus = y if y_defined else actual_y
        if commit and y is not None:
            def write(old):
                return (old & 0xFF00) | (y & 0xFF) if byte else y
            if dest == 'RAM':
                self.ram[addr] = write(self.ram[addr])
            if dest in ('ACC', 'ACCST'):
                self.acc = write(self.acc)
        if commit and not sre_n:
            if flags:
                st = (st & 0xF0) | flags['Z'] | flags['C'] << 1 | flags['N'] << 2 | flags['OVR'] << 3
            if link is not None:
                st = (st & ~0x10) | link << 4
            st = (st | st_set) & ~st_clr
            if dest in ('ST', 'ACCST'):
                st = (st & 0xF0) | (y & 0x0F) if byte else y & 0xFF
            self.st = st
        if dle:
            self.dheld = yin if oey_n else y_bus
        if self.phase2:
            self.phase2 = False
        elif imm and not ien_n:
            self.held, self.phase2 = i_pins, True
        return out


# ------------------------------------------------------------------ self-test
def selftest():
    """Check the model against the datasheet's worked examples."""
    # Figure 5: rotate by n = 4.
    assert rotate(0b0001_0011_0111_1111, 4, False) == 0b0011_0111_1111_0001
    assert rotate(0b0001_0011_0111_1111, 4, True) == 0b0001_0011_1111_0111

    def run(m, instr, **kw):
        args = dict(ien_n=0, sre_n=0, dle=0, oey_n=0, oet=0, yin=0, tin=0)
        args.update(kw)
        out = m.step(instr, **args)
        if is_immediate(DECODE[instr]):
            out = m.step(0, **args)
        return out

    def enc(bw, q, a, b, c):
        return bw << 15 | q << 13 | a << 9 | b << 5 | c

    # Figure 7: rotate and merge, n = 4. MDAR: U = D, R/dest = ACC, mask = RAM.
    m = Am29116()
    m.acc, m.ram[3] = 0b1010_1010_1010_1010, 0b0000_1111_0000_1111
    m.dheld = 0b0011_0001_0101_0110
    run(m, enc(1, 1, 4, 0b1000, 3))
    assert m.acc == 0b1010_0101_1010_0011, bin(m.acc)

    # Figure 9: rotate and compare, n = 4, Z = 1. CDRA: U = D, R = RAM, mask = ACC.
    m = Am29116()
    m.dheld, m.ram[0], m.acc = 0b0011_0001_0101_0110, 0b0001_0101_1111_0000, 0b0000_0000_1111_1111
    run(m, enc(1, 1, 4, 0b0100, 0))
    assert m.st & 1 == 1

    # CRC: feed "123456789" one bit at a time through LINK (SETST/RSTST SL),
    # then CRCF or CRCR on R0 with the polynomial in ACC.
    def crc(forward, poly):
        m = Am29116()
        m.acc = poly
        for ch in b"123456789":
            for k in range(8):
                bit = (ch >> (7 - k) if forward else ch >> k) & 1
                run(m, enc(0, 3, 0b1011 if bit else 0b1010, 0b1010, 0b00101))
                run(m, enc(1, 2, 0b0110, 0b0011 if forward else 0b1001, 0))
        return m.ram[0]
    assert crc(True, 0x1021) == 0x31C3      # CRC-16/XMODEM check value
    assert crc(False, 0xA001) == 0xBB3D     # CRC-16/ARC check value

    # Every defined encoding, counted by class.
    counts = {}
    for sem in DECODE:
        if sem:
            counts[sem[0]] = counts.get(sem[0], 0) + 1
    return counts


# ------------------------------------------------------------------ stimulus
def gen(cycles, seed, sweep=False):
    """Random stimulus. With sweep, every instruction word appears once, in
    random order (plus a data cycle after each immediate instruction)."""
    rnd = random.Random(seed)
    # Pick the instruction class first, then an encoding within it, so rare
    # classes (TEST, CRC, status) are exercised as often as common ones.
    by_class = {}
    for i, sem in enumerate(DECODE):
        if sem:
            by_class.setdefault(sem[0], []).append(i)
    classes = sorted(by_class)
    words = list(range(1 << 16))
    rnd.shuffle(words)
    phase2 = False
    while cycles > 0 or (sweep and words):
        cycles -= 1
        if phase2:
            i = rnd.getrandbits(16)
        elif sweep:
            if not words:
                break
            i = words.pop()
        elif rnd.random() < 0.1:
            i = rnd.getrandbits(16)
        else:
            i = rnd.choice(by_class[rnd.choice(classes)])
        ien_n = int(rnd.random() < 0.08)
        sre_n = int(rnd.random() < 0.08)
        dle = rnd.getrandbits(1)
        oey_n = int(rnd.random() < 0.25)
        oet = rnd.getrandbits(1)
        print(f"{i:04x} {ien_n} {sre_n} {dle} {oey_n} {oet} "
              f"{rnd.getrandbits(16):04x} {rnd.getrandbits(4):x}")
        phase2 = (not phase2) and is_immediate(DECODE[i]) and not ien_n


# ------------------------------------------------------------------ checking
def check(stim_path, trace_path):
    m = Am29116()
    errors = 0
    with open(stim_path) as fs, open(trace_path) as ft:
        for cycle, (sl, tl) in enumerate(zip(fs, ft)):
            i, ien_n, sre_n, dle, oey_n, oet, yin, tin = (int(x, 16) for x in sl.split())
            t = [int(x, 16) for x in tl.split()]
            r_y, r_ct, r_t, r_acc, r_st, r_d, r_ram = t[0], t[1], t[2], t[3], t[4], t[5], t[6:38]
            instr = m.held if m.phase2 else i
            y, ct, tout = m.step(i, ien_n, sre_n, dle, oey_n, oet, yin, tin, actual_y=r_y)
            got = dict(Y=r_y, CT=r_ct, T=r_t, ACC=r_acc, ST=r_st, D=r_d)
            exp = dict(Y=r_y if y is None else y, CT=ct, T=tout, ACC=m.acc, ST=m.st, D=m.dheld)
            bad = [k for k in exp if exp[k] != got[k]]
            bad += [f"R{k}" for k in range(32) if r_ram[k] != m.ram[k]]
            if bad:
                errors += 1
                if errors <= 10:
                    print(f"cycle {cycle}: instr {instr:04x} {DECODE[instr]} mismatch {bad}")
                    for k in [k for k in bad if k in exp]:
                        print(f"   {k}: expected {exp[k]:x} got {got[k]:x}")
                    for k in [k for k in bad if k.startswith('R')]:
                        j = int(k[1:])
                        print(f"   {k}: expected {m.ram[j]:04x} got {r_ram[j]:04x}")
                # resynchronise so one error does not cascade
                m.acc, m.st, m.dheld, m.ram = r_acc, r_st, r_d, list(r_ram)
    print(f"{'FAIL' if errors else 'PASS'} tb_am29116 ({cycle + 1} cycles, {errors} mismatching)")
    return errors == 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'selftest':
        counts = selftest()
        print(f"PASS model selftest ({sum(counts.values())} defined encodings: "
              + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + ")")
    elif cmd == 'gen':
        gen(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == 'sweep':
        gen(0, int(sys.argv[2]), sweep=True)
    elif cmd == 'check':
        sys.exit(0 if check(sys.argv[2], sys.argv[3]) else 1)
    else:
        sys.exit(__doc__)
