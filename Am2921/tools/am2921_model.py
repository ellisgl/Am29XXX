#!/usr/bin/env python3
"""Reference model of the Am2921 one-of-eight decoder with three-state outputs
and polarity control, from the 1985 data book function table, separately
from the RTL.

Usage:
    am2921_model.py selftest
    am2921_model.py gen <lines> <seed>
    am2921_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'A B C E1_n E2_n E3 E4 POL OE1_n OE2_n'.split()
OUTS = 'Y Y_oe'.split()


def outputs(s):
    """The function table, row by row: disabled outputs sit at the inactive
    level (LOW for POL LOW, HIGH for POL HIGH); the selected one is active."""
    oe = int(not s['OE1_n'] and not s['OE2_n'])
    enabled = s['E1_n'] == 0 and s['E2_n'] == 0 and s['E3'] == 1 and s['E4'] == 1
    n = s['C'] << 2 | s['B'] << 1 | s['A']
    y = 0
    for i in range(8):
        active = enabled and i == n
        level = (1 if active else 0) if s['POL'] == 0 else (0 if active else 1)
        y |= level << i
    return dict(Y=y if oe else None, Y_oe=oe)


def selftest():
    bad = 0
    base = dict(A=0, B=0, C=0, E1_n=0, E2_n=0, E3=1, E4=1, POL=0, OE1_n=0, OE2_n=0)
    for s, want in ((base, 0x01), (dict(base, A=1, C=1), 0x20), (dict(base, POL=1, B=1), 0xFB),
                    (dict(base, E3=0), 0x00), (dict(base, E1_n=1, POL=1), 0xFF)):
        got = outputs(s)['Y']
        if got != want:
            bad += 1
            print('selftest: %s: got %02x, want %02x' % (s, got, want))
    if outputs(dict(base, OE2_n=1)) != dict(Y=None, Y_oe=0):
        bad += 1
        print('selftest: OE2 HIGH should float the outputs')
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    for _ in range(lines):
        en = rng.random() < 0.6
        v = [rng.getrandbits(1) for _ in range(3)]
        v += [0, 0, 1, 1] if en else [rng.getrandbits(1) for _ in range(4)]
        v += [rng.getrandbits(1), int(rng.random() < 0.15), int(rng.random() < 0.15)]
        print(' '.join('%x' % x for x in v))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(OUTS, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2921: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = outputs(s)
        diff = [k for k in OUTS if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2921 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2921: %d lines, %d mismatches' % (len(stim), bad))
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
