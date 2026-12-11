#!/usr/bin/env python3
"""Reference model of the Am2920 octal D flip-flop with clear, clock enable and
three-state control, from the 1985 data book function table, separately from
the RTL. CLR is asynchronous: while it is LOW the register reads 0 before and
after the clock edge.

Usage:
    am2920_model.py selftest
    am2920_model.py gen <cycles> <seed>
    am2920_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'CLR_n E_n OE_n D'.split()
OUTS = 'Y Y_oe'.split()
TRACE = OUTS + ['Q']


class Am2920:
    def __init__(self):
        self.q = 0

    def outputs(self, s):
        if not s['CLR_n']:
            self.q = 0
        oe = 1 - s['OE_n']
        return dict(Y=self.q if oe else None, Y_oe=oe)

    def step(self, s):
        o = self.outputs(s)
        if s['CLR_n'] and not s['E_n']:
            self.q = s['D']
        return [o[k] for k in OUTS] + [self.q]


def selftest():
    c, bad = Am2920(), 0
    cases = [  # inputs, outputs before the edge, Q after
        (dict(CLR_n=1, E_n=0, OE_n=0, D=0x5A), dict(Y=0x00, Y_oe=1), 0x5A),
        (dict(CLR_n=1, E_n=1, OE_n=0, D=0xFF), dict(Y=0x5A, Y_oe=1), 0x5A),
        (dict(CLR_n=1, E_n=1, OE_n=1, D=0xFF), dict(Y=None, Y_oe=0), 0x5A),
        (dict(CLR_n=0, E_n=0, OE_n=0, D=0xFF), dict(Y=0x00, Y_oe=1), 0x00),
    ]
    for s, want, q in cases:
        got = c.step(s)
        if dict(zip(OUTS, got)) != want or got[-1] != q:
            bad += 1
            print('selftest: %s: got %s, want %s Q %x' % (s, got, want, q))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        print('%x %x %x %02x' % (int(rng.random() > 0.05), int(rng.random() < 0.4),
                                 int(rng.random() < 0.3), rng.getrandbits(8)))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2920: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip, bad = Am2920(), 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2920 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2920: %d cycles, %d mismatches' % (len(stim), bad))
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
