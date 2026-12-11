#!/usr/bin/env python3
"""Reference model of the Am29501 multi-port pipelined processor.

Written from the 1985 data book's pin description, Control Input Function
Tables 1-11 and detailed description, separately from the RTL. The readings
(operand tables over the prose, the borrow sense of COUT, P and G in the
subtractions) are in docs/datasheet-notes.md.

The selftest checks the ALU on every operation and mode against plain
integer arithmetic, two slices cascaded as a 16-bit ALU, and the register
ring.

Usage:
    am29501_model.py selftest
    am29501_model.py gen <cycles> <seed>
    am29501_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'I CIN SEIN MI DIO_in MIO_in'.split()
OUTS = 'DIO_out DIO_oe MIO_out MIO_oe COUT P_n G_n OVR ZERO SEOUT'.split()
STATE = 'A1 A2 A3 B1 B2 B3'.split()
TRACE = OUTS + STATE
GATED = {'DIO_out': 'DIO_oe', 'MIO_out': 'MIO_oe'}
REGS = STATE


def field(i, hi, lo):
    return i >> lo & ((1 << (hi - lo + 1)) - 1)


def alu(op, mode, r, s, cin):
    """F, COUT, P_n, G_n, OVR. op: 0 R+S+C, 1 R-S-C, 2 R+C, 3 S-R-C; or logic."""
    if mode == 3:
        f = [r ^ s, r & s, ~r & 0xFF, r | s][op]
        return f, 0, 1, 1, 0
    a, b, bor = [(r, s, 0), (r, ~s & 0xFF, 1), (r, 0, 0), (~r & 0xFF, s, 1)][op]
    c0 = cin ^ bor
    total = a + b + c0
    f, c8 = total & 0xFF, total >> 8
    c7 = ((a & 0x7F) + (b & 0x7F) + c0) >> 7
    gc = (a + b) >> 8
    pc = int((a ^ b) == 0xFF)
    if bor:                         # borrow sense: generate / propagate a borrow
        g, p = int(not gc and not pc), int(not gc)
        cout = 1 - c8
    else:
        g, p, cout = gc, pc, c8
    ovr = c7 ^ c8
    if mode == 0:
        return f, cout, 1 - p, 1 - g, ovr
    if mode == 2:
        return f, 1, 1 - p, 0, ovr
    return f, 0, 1, 1, ovr


class Am29501:
    def __init__(self):
        self.r = dict.fromkeys(REGS, 0)

    def comb(self, s):
        i, g = s['I'], self.r
        regs = [g[k] for k in REGS]
        dio_oe = 1 - (i & 1)
        dio_out = [g['A2'], g['A3'], g['B2'], g['B3']][field(i, 3, 2)]
        di = dio_out if dio_oe else s['DIO_in']
        mio_oe = 1 - (i >> 1 & 1)
        msel = field(i, 6, 4)
        r_op = (regs + [0xFF if s['SEIN'] else 0, 0])[field(i, 25, 23)]
        ssel = field(i, 28, 26)
        if ssel == 7:                   # the MIO port
            if mio_oe and msel == 6:
                s_op = s['MIO_in']      # the ALU's own loop: read the pins
            elif mio_oe:
                s_op = (regs + [None, di])[msel]
            else:
                s_op = s['MIO_in']
        else:
            s_op = (regs + [s['MI']])[ssel]
        f, cout, p_n, g_n, ovr = alu(field(i, 22, 21), field(i, 20, 19), r_op, s_op, s['CIN'])
        mio_out = (regs + [f, di])[msel]
        mio = mio_out if mio_oe else s['MIO_in']
        return dict(DIO_out=dio_out, DIO_oe=dio_oe, MIO_out=mio_out, MIO_oe=mio_oe, COUT=cout,
                    P_n=p_n, G_n=g_n, OVR=ovr, ZERO=int(f == 0), SEOUT=s_op >> 7,
                    f=f, di=di, mio=mio)

    def outputs(self, s):
        c = self.comb(s)
        o = {k: c[k] for k in OUTS}
        for k, oe in GATED.items():
            if not o[oe]:
                o[k] = None
        return o

    def clock(self, s):
        c, i, g = self.comb(s), s['I'], self.r
        f, di, mio, mi = c['f'], c['di'], c['mio'], s['MI']
        src = {'A1': (mi, di, g['B3']), 'A2': (mio, f, g['A1']), 'A3': (mi, f, g['A2']),
               'B1': (mi, di, g['A3']), 'B2': (mio, f, g['B1']), 'B3': (mi, f, g['B2'])}
        new = {}
        for k, lo in zip(REGS, (7, 9, 11, 13, 15, 17)):
            sel = field(i, lo + 1, lo)
            new[k] = g[k] if sel == 3 else src[k][sel]
        self.r = new

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.r[k] for k in REGS]


def instr(dio_oe_n=1, mio_oe_n=1, dio=0, mio=0, regs=(3,) * 6, op=0, mode=0, rs=0, ss=0):
    i = dio_oe_n | mio_oe_n << 1 | dio << 2 | mio << 4
    for k, sel in enumerate(regs):
        i |= sel << (7 + 2 * k)
    return i | mode << 19 | op << 21 | rs << 23 | ss << 26


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            if bad <= 10:
                print('selftest: %s: got %s, want %s' % (what, got, want))

    for r in range(0, 256, 3):
        for s in range(0, 256, 5):
            for cin in (0, 1):
                f, cout, _, _, _ = alu(0, 0, r, s, cin)
                expect('add', (f, cout), ((r + s + cin) & 255, (r + s + cin) >> 8))
                f, cout, _, _, _ = alu(1, 0, r, s, cin)
                expect('sub (true borrow)', (f, cout), ((r - s - cin) & 255, int(r - s - cin < 0)))
                f, cout, _, _, _ = alu(3, 0, r, s, cin)
                expect('rsub', (f, cout), ((s - r - cin) & 255, int(s - r - cin < 0)))
                sr, ss = r - 256 * (r >> 7), s - 256 * (s >> 7)
                ovr = alu(1, 0, r, s, cin)[4]
                expect('sub overflow', ovr, int(not -128 <= sr - ss - cin <= 127))
                expect('inhibit', alu(0, 1, r, s, cin)[1:4], (0, 1, 1))
                expect('force', (alu(1, 2, r, s, cin)[1], alu(1, 2, r, s, cin)[3]), (1, 0))
            expect('logic', [alu(op, 3, r, s, 0)[0] for op in range(4)],
                   [r ^ s, r & s, 255 - r, r | s])
    # two slices as a 16-bit ALU: COUT -> CIN, also through G and P
    rng = random.Random(9)
    for _ in range(3000):
        x, y, op = rng.getrandbits(16), rng.getrandbits(16), rng.choice((0, 1, 3))
        lo = alu(op, 0, x & 255, y & 255, 0)
        hi = alu(op, 0, x >> 8, y >> 8, lo[1])
        want = {0: x + y, 1: x - y, 3: y - x}[op] & 0xFFFF
        expect('16-bit op %d' % op, hi[0] << 8 | lo[0], want)
        for cin in (0, 1):                           # Am2902: G + P.CIN = COUT
            f, cout, p_n, g_n, _ = alu(op, 0, x & 255, y & 255, cin)
            expect('lookahead op %d' % op, (1 - g_n) | ((1 - p_n) & cin), cout)
    # the register ring: all registers take the preceding one
    c = Am29501()
    c.r = dict(zip(REGS, (1, 2, 3, 4, 5, 6)))
    c.step(dict(I=instr(regs=(2,) * 6), CIN=0, SEIN=0, MI=0, DIO_in=0, MIO_in=0))
    expect('ring', [c.r[k] for k in REGS], [6, 1, 2, 3, 4, 5])
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        i = rng.getrandbits(29)
        if rng.random() < 0.5:          # more holds, so values live longer
            for k in range(6):
                if rng.random() < 0.5:
                    i |= 3 << (7 + 2 * k)
        s = dict(I=i, CIN=rng.randrange(2), SEIN=rng.randrange(2), MI=rng.getrandbits(8),
                 DIO_in=rng.getrandbits(8), MIO_in=rng.getrandbits(8))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am29501: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip = Am29501()
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29501 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                            for k in diff)))
    print('am29501: %d cycles, %d mismatches' % (len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
