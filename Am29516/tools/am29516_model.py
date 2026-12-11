#!/usr/bin/env python3
"""Reference model of the Am29516 and Am29517 16 x 16-bit parallel multipliers.

Written from the 1985 data book's pin description and input/output format
tables, separately from the RTL. One model covers both parts: the Am29516
has a clock per register (CLKX, CLKY, CLKM, CLKL), the Am29517 one clock
and the enables ENX, ENY and ENP. A stimulus line says which registers load
at its edge.

The selftest checks the output formats with known products (fractional and
integer, signed, unsigned and mixed, FA, rounding, the -1 x -1 overflow).

Usage:
    am29516_model.py selftest
    am29516_model.py gen <cycles> <seed> [517]
    am29516_model.py check <stim> <trace> [517]
"""
import random
import sys

COMMON = 'X XM Y_in YM RND FA FT MSPSEL OEP_n OEL_n'.split()
FIELDS = {'516': 'CX CY CM CL'.split() + COMMON, '517': 'ENX_n ENY_n ENP_n'.split() + COMMON}
OUTS = 'P P_oe Y_out Y_oe'.split()
STATE = 'XR YR MSPR LSPR'.split()
TRACE = OUTS + STATE
GATED = {'P': 'P_oe', 'Y_out': 'Y_oe'}


def value(v, signed):
    return v - 0x10000 if signed and v & 0x8000 else v


def product(x, xm, y, ym, rnd, fa):
    """MSP, LSP of the array."""
    p = (value(x, xm) * value(y, ym) + (rnd << (15 if fa else 14))) & 0xFFFFFFFF
    if fa:
        return p >> 16, p & 0xFFFF
    return (p >> 15) & 0xFFFF, (p >> 16 & 0x8000) | (p & 0x7FFF)


class Am29516:
    def __init__(self, part='516'):
        self.part = part
        self.x = self.xm = self.y = self.ym = self.rnd = 0
        self.msp = self.lsp = 0

    def loads(self, s):
        """Which registers load at this line's edge: X, Y, MSP, LSP."""
        if self.part == '516':
            return s['CX'], s['CY'], s['CM'], s['CL']
        return 1 - s['ENX_n'], 1 - s['ENY_n'], 1 - s['ENP_n'], 1 - s['ENP_n']

    def comb(self, s):
        msp, lsp = product(self.x, self.xm, self.y, self.ym, self.rnd, s['FA'])
        mo, lo = (msp, lsp) if s['FT'] else (self.msp, self.lsp)
        return msp, lsp, mo, lo

    def outputs(self, s):
        _, _, mo, lo = self.comb(s)
        o = {'P': lo if s['MSPSEL'] else mo, 'P_oe': 1 - s['OEP_n'], 'Y_out': lo,
             'Y_oe': 1 - s['OEL_n']}
        for k, oe in GATED.items():
            if not o[oe]:
                o[k] = None
        return o

    def clock(self, s):
        lx, ly, lm, ll = self.loads(s)
        msp, lsp, _, lo = self.comb(s)
        y = s['Y_in'] if s['OEL_n'] else lo
        if lm:
            self.msp = msp
        if ll:
            self.lsp = lsp
        if lx:
            self.x, self.xm = s['X'], s['XM']
        if ly:
            self.y, self.ym = y, s['YM']
        if lx or ly:
            self.rnd = s['RND']

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.x | self.xm << 16, self.y | self.ym << 16,
                                       self.msp, self.lsp]


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %04x %04x, want %04x %04x' % ((what,) + got + want))

    # integer formats, FA = 1
    expect('unsigned', product(0xFFFF, 0, 0xFFFF, 0, 0, 1), (0xFFFE, 0x0001))
    expect('signed -1 x -1', product(0xFFFF, 1, 0xFFFF, 1, 0, 1), (0x0000, 0x0001))
    expect('mixed -1 x 65535', product(0xFFFF, 1, 0xFFFF, 0, 0, 1), (0xFFFF, 0x0001))
    expect('signed -32768 x 2', product(0x8000, 1, 2, 1, 0, 1), (0xFFFF, 0x0000))
    # fractional two's complement: 0.5 x 0.5 = 0.25
    expect('0.5 x 0.5, FA = 1', product(0x4000, 1, 0x4000, 1, 0, 1), (0x1000, 0x0000))
    expect('0.5 x 0.5, FA = 0', product(0x4000, 1, 0x4000, 1, 0, 0), (0x2000, 0x0000))
    expect('-0.5 x 0.5, FA = 0 (sign in LSP 15)', product(0xC000, 1, 0x4000, 1, 0, 0),
           (0xE000, 0x8000))
    expect('-1 x -1 overflow, FA = 0', product(0x8000, 1, 0x8000, 1, 0, 0), (0x8000, 0x0000))
    # rounding: just below the MSP
    expect('round up, FA = 1', product(0x00FF, 0, 0x0081, 0, 1, 1), (0x0001, 0x007F))
    expect('round, FA = 0', product(0x4001, 1, 0x0001, 1, 1, 0), (0x0001, 0x0001))
    # registers and ports
    c = Am29516('517')
    s = dict(ENX_n=0, ENY_n=0, ENP_n=1, X=3, XM=0, Y_in=5, YM=0, RND=0, FA=1, FT=0, MSPSEL=1,
             OEP_n=0, OEL_n=1)
    c.step(s)
    o = c.outputs(dict(s, FT=1))
    expect('feedthrough', (o['P'], 0), (15, 0))
    c.step(dict(s, ENX_n=1, ENY_n=1, ENP_n=0))
    expect('LSP register', (c.lsp, c.msp), (15, 0))
    c.step(dict(s, ENX_n=1, ENY_n=0, OEL_n=0, ENP_n=1))      # Y loads the LSP off the port
    expect('Y from the LSP', (c.y, 0), (15, 0))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed, part='516'):
    rng = random.Random(seed)

    def operand():
        r = rng.random()
        if r < 0.1:
            return rng.choice([0, 1, 0x7FFF, 0x8000, 0xFFFF])
        return rng.getrandbits(16)

    for _ in range(cycles):
        s = dict(X=operand(), XM=rng.randrange(2), Y_in=operand(), YM=rng.randrange(2),
                 RND=int(rng.random() < 0.3), FA=int(rng.random() < 0.7),
                 FT=int(rng.random() < 0.2), MSPSEL=rng.randrange(2),
                 OEP_n=int(rng.random() < 0.2), OEL_n=int(rng.random() < 0.7))
        if part == '516':
            s.update(CX=int(rng.random() < 0.5), CY=int(rng.random() < 0.5),
                     CM=int(rng.random() < 0.5), CL=int(rng.random() < 0.5))
        else:
            s.update(ENX_n=int(rng.random() < 0.5), ENY_n=int(rng.random() < 0.5),
                     ENP_n=int(rng.random() < 0.5))
        print(' '.join('%x' % s[f] for f in FIELDS[part]))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='516'):
    name = 'am29' + part
    stim = [dict(zip(FIELDS[part], v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am29516(part)
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s line %d: %s' % (name, n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('%s: %d cycles, %d mismatches' % (name, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]), argv[4] if len(argv) > 4 else '516')
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], argv[4] if len(argv) > 4 else '516')
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
