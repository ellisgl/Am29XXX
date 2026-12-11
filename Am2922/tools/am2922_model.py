#!/usr/bin/env python3
"""Reference model of the Am2922 eight-input multiplexer with control register.

Written from the 1985 datasheet's function table and pin description,
separately from the RTL. The selftest checks every row of the function
table.

Usage:
    am2922_model.py selftest
    am2922_model.py gen <cycles> <seed>
    am2922_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'D A B C POL RE_n CLR_n ME_n OE_n'.split()
OUTS = 'Y Y_oe'.split()
STATE = 'Q'.split()                 # {POL, C, B, A}
TRACE = OUTS + STATE
GATED = {'Y': 'Y_oe'}


class Am2922:
    def __init__(self):
        self.q = 0

    def outputs(self, s):
        if not s['CLR_n']:          # asynchronous clear
            self.q = 0
        sel, pol = self.q & 7, self.q >> 3
        m = 0 if s['ME_n'] else s['D'] >> sel & 1
        y = m if pol else 1 - m
        oe = 1 - s['OE_n']
        return {'Y': y if oe else None, 'Y_oe': oe}

    def clock(self, s):
        if s['CLR_n'] and not s['RE_n']:
            self.q = s['POL'] << 3 | s['C'] << 2 | s['B'] << 1 | s['A']

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.q]


def pins(**kw):
    s = dict(D=0, A=0, B=0, C=0, POL=0, RE_n=1, CLR_n=1, ME_n=0, OE_n=0)
    s.update(kw)
    return s


def selftest():
    """The function table, row by row."""
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (what, got, want))

    c = Am2922()
    c.q = 0xF
    expect('clear, ME HIGH', c.outputs(pins(CLR_n=0, ME_n=1))['Y'], 1)
    for d in (0, 1):
        expect('clear, ME LOW: NOT D0', c.outputs(pins(CLR_n=0, D=d))['Y'], 1 - d)
    expect('clear, OE HIGH', c.outputs(pins(CLR_n=0, OE_n=1)), {'Y': None, 'Y_oe': 0})
    for pol in (0, 1):
        for sel in range(8):
            c.step(pins(RE_n=0, POL=pol, A=sel & 1, B=sel >> 1 & 1, C=sel >> 2))
            for d in range(256):
                want = d >> sel & 1
                expect('select %d POL %d' % (sel, pol), c.outputs(pins(D=d))['Y'],
                       want if pol else 1 - want)
            c.step(pins(RE_n=1, POL=1 - pol, A=1 - (sel & 1)))   # register disable: no change
            expect('register disable', c.q, pol << 3 | sel)
        expect('multiplexer disable', c.outputs(pins(ME_n=1, D=0xFF))['Y'], 1 - pol)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for n in range(cycles):
        s = dict(D=rng.getrandbits(8), A=rng.randrange(2), B=rng.randrange(2), C=rng.randrange(2),
                 POL=rng.randrange(2), RE_n=int(rng.random() < 0.6),
                 CLR_n=int(n > 0 and rng.random() > 0.03), ME_n=int(rng.random() < 0.15),
                 OE_n=int(rng.random() < 0.15))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2922: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip = Am2922()
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2922 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2922: %d cycles, %d mismatches' % (len(stim), bad))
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
