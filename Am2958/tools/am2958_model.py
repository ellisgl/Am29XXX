#!/usr/bin/env python3
"""Reference model of the Am2958 octal inverting three-state buffer, from the
data book function table, separately from the RTL.

Usage:
    am2958_model.py selftest
    am2958_model.py gen <lines> <seed>
    am2958_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'G1_n G2_n A1 A2'.split()
OUTS = 'Y1 Y1_oe Y2 Y2_oe'.split()


def outputs(s):
    o = {}
    for g in '12':
        oe = 1 - s['G%s_n' % g]
        o['Y' + g] = (~s['A' + g] & 0xF) if oe else None
        o['Y%s_oe' % g] = oe
    return o


def selftest():
    bad = 0
    for s, want in ((dict(G1_n=0, G2_n=1, A1=0b0110, A2=0), dict(Y1=0b1001, Y1_oe=1, Y2=None, Y2_oe=0)),
                    (dict(G1_n=1, G2_n=0, A1=0, A2=0b1111), dict(Y1=None, Y1_oe=0, Y2=0, Y2_oe=1))):
        if outputs(s) != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (s, outputs(s), want))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    for _ in range(lines):
        print('%x %x %x %x' % (int(rng.random() < 0.3), int(rng.random() < 0.3),
                               rng.getrandbits(4), rng.getrandbits(4)))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(OUTS, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2958: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = outputs(s)
        diff = [k for k in OUTS if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2958 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2958: %d lines, %d mismatches' % (len(stim), bad))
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
