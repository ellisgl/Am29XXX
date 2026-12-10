#!/usr/bin/env python3
"""Reference model of the Am29337 16-bit bounds checker.

Written from Tables 1 and 2 of the datasheet (docs/Am29337_1988-databook.pdf)
separately from the RTL. The selftest checks the 16-bit Table 2 regions and
a 32-bit array (Figure 1: least significant slice first, SIGNED only on the
most significant slice) against integer comparisons.

Usage:
    am29337_model.py selftest
    am29337_model.py gen <cycles> <seed>      single slice
    am29337_model.py check <stim> <trace>
    am29337_model.py cgen <cycles> <seed>     32-bit array (Figure 1)
    am29337_model.py ccheck <stim> <trace>
Stimulus (hex): D ENL ENU CIL CIU SIGNED       (cascade: D is 32 bits)
Trace (hex):    COL COU OOB L U   (before the clock edge; L U after it)
                cascade: COL COU OOB of the most significant slice
"""
import random
import sys

FIELDS = 'D ENL ENU CIL CIU SIGNED'.split()


def val(x, bits, signed):
    return x - (1 << bits) if signed and x >> (bits - 1) else x


def compare(l, u, d, cil, ciu, signed, bits=16):
    """Table 1 for one slice of 'bits' bits (or a whole array)."""
    L, U, D = (val(x, bits, signed) for x in (l, u, d))
    col = int(L < D or (L == D and cil))
    cou = int(D < U or (D == U and ciu))
    return col, cou, int(not (col and cou))


class Am29337:
    def __init__(self):
        self.l = 0
        self.u = 0

    def step(self, s):
        out = compare(self.l, self.u, s['D'], s['CIL'], s['CIU'], s['SIGNED'])
        if s['ENL']:
            self.l = s['D']
        if s['ENU']:
            self.u = s['D']
        return list(out) + [self.l, self.u]


def array32(l, u, d, cil, ciu, signed):
    """Figure 1: two slices, the low one unsigned, carries low to high."""
    lo = compare(l & 0xFFFF, u & 0xFFFF, d & 0xFFFF, cil, ciu, 0)
    return compare(l >> 16, u >> 16, d >> 16, lo[0], lo[1], signed)


def selftest():
    bad = 0
    rng = random.Random(7)
    region = {}
    for _ in range(20000):
        signed = rng.randrange(2)
        l, u = rng.getrandbits(16), rng.getrandbits(16)
        d = rng.choice([l, u, (l + 1) & 0xFFFF, (u - 1) & 0xFFFF, rng.getrandbits(16)])
        cil, ciu = rng.randrange(2), rng.randrange(2)
        col, cou, oob = compare(l, u, d, cil, ciu, signed)
        L, U, D = (val(x, 16, signed) for x in (l, u, d))
        # Table 2 descriptions.
        lo_ok = L <= D if cil else L < D
        hi_ok = D <= U if ciu else D < U
        if (col, cou, oob) != (int(lo_ok), int(hi_ok), int(not (lo_ok and hi_ok))):
            bad += 1
        region[(col, cou)] = region.get((col, cou), 0) + 1
        # 32-bit array against whole-word comparisons.
        l, u = rng.getrandbits(32), rng.getrandbits(32)
        d = rng.choice([l, u, (l + 1) & 0xFFFFFFFF, (u - 1) & 0xFFFFFFFF,
                        (l & 0xFFFF0000) | rng.getrandbits(16), rng.getrandbits(32)])
        if array32(l, u, d, cil, ciu, signed) != compare(l, u, d, cil, ciu, signed, 32):
            bad += 1
            if bad < 5:
                print('array %08x %08x %08x' % (l, u, d))
    if len(region) != 4:
        bad += 1
        print('regions seen: %s' % region)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def rand_d(rng, regs, bits):
    m = (1 << bits) - 1
    l, u = regs
    return rng.choice([l, u, (l + 1) & m, (l - 1) & m, (u + 1) & m, (u - 1) & m,
                       rng.getrandbits(bits), rng.getrandbits(bits)])


def gen(cycles, seed, bits=16):
    rng = random.Random(seed)
    regs = [0, 0]
    for _ in range(cycles):
        d = rand_d(rng, regs, bits)
        if bits == 32 and rng.random() < 0.3:      # equal high halves
            d = (rng.choice(regs) & 0xFFFF0000) | rng.getrandbits(16)
        s = dict(D=d, ENL=int(rng.random() < 0.1), ENU=int(rng.random() < 0.1),
                 CIL=rng.randrange(2), CIU=rng.randrange(2), SIGNED=rng.randrange(2))
        if s['ENL']:
            regs[0] = d
        if s['ENU']:
            regs[1] = d
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x else -1 for x in l.split()] for l in open(path) if l.strip()]


def check(stim_path, trace_path, cascade=False):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = read(trace_path)
    tag = 'am29337 cascade' if cascade else 'am29337'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    chip = Am29337()
    l = u = 0
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        if cascade:
            want = list(array32(l, u, s['D'], s['CIL'], s['CIU'], s['SIGNED']))
            if s['ENL']:
                l = s['D']
            if s['ENU']:
                u = s['D']
        else:
            want = chip.step(s)
        if want != t:
            bad += 1
            if bad <= 10:
                print('%s line %d: want %s got %s' % (tag, n, ' '.join('%x' % w for w in want),
                                                       ' '.join('%x' % g for g in t)))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd in ('gen', 'cgen'):
        gen(int(argv[2]), int(argv[3]), 32 if cmd == 'cgen' else 16)
        return 0
    if cmd in ('check', 'ccheck'):
        return check(argv[2], argv[3], cmd == 'ccheck')
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
