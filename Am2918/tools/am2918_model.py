#!/usr/bin/env python3
"""Reference model of the Am2918 quad D register with standard and three-state
outputs, from the 1985 data book truth table, separately from the RTL.

Usage:
    am2918_model.py selftest
    am2918_model.py gen <cycles> <seed>
    am2918_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'D OE_n'.split()
OUTS = 'Q Y Y_oe'.split()
TRACE = OUTS + ['QN']


class Am2918:
    def __init__(self):
        self.q = 0

    def outputs(self, s):
        oe = 1 - s['OE_n']
        return dict(Q=self.q, Y=self.q if oe else None, Y_oe=oe)

    def step(self, s):
        o = self.outputs(s)
        self.q = s['D']
        return [o[k] for k in OUTS] + [self.q]


def selftest():
    c, bad = Am2918(), 0
    c.step(dict(D=0xA, OE_n=1))
    for want, got in ((dict(Q=0xA, Y=None, Y_oe=0), c.outputs(dict(OE_n=1))),
                      (dict(Q=0xA, Y=0xA, Y_oe=1), c.outputs(dict(OE_n=0)))):
        if want != got:
            bad += 1
            print('selftest: got %s, want %s' % (got, want))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        print('%x %x' % (rng.getrandbits(4), int(rng.random() < 0.3)))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2918: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip, bad = Am2918(), 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2918 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2918: %d cycles, %d mismatches' % (len(stim), bad))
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
