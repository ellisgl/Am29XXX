#!/usr/bin/env python3
"""Reference model of the Am2956 and Am2957 octal latches with three-state
outputs, and of Am2956_CLK and Am2957_CLK, from the 1985 data book function
tables, separately from the RTL. The Am2957 inverts.

Latch parts: each line is a settled state (the latches follow D while G is
HIGH). _CLK parts: each line is one CLK edge, outputs before it; the
register loads D at the edge while G is HIGH.

Usage:
    am2956_model.py selftest
    am2956_model.py gen <lines> <seed>
    am2956_model.py check <stim> <trace> [2956|2957] [clk]
"""
import random
import sys

FIELDS = 'G OE_n D'.split()
OUTS = 'Y Y_oe'.split()
TRACE = OUTS + ['Q']


class Am2956:
    def __init__(self, part='2956', clocked=False):
        self.inv = 0xFF if part == '2957' else 0
        self.clocked = clocked
        self.q = 0

    def outputs(self, s):
        oe = 1 - s['OE_n']
        return dict(Y=self.q ^ self.inv if oe else None, Y_oe=oe)

    def step(self, s):
        if self.clocked:
            o = self.outputs(s)
        if s['G']:
            self.q = s['D']
        if not self.clocked:
            o = self.outputs(s)
        return [o[k] for k in OUTS] + [self.q]


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (what, got, want))

    for part, inv in (('2956', 0), ('2957', 0xFF)):
        c = Am2956(part)
        expect(part + ' transparent', c.step(dict(G=1, OE_n=0, D=0x96))[0], 0x96 ^ inv)
        expect(part + ' latched', c.step(dict(G=0, OE_n=0, D=0x00))[0], 0x96 ^ inv)
        expect(part + ' Hi-Z', c.step(dict(G=0, OE_n=1, D=0x00))[:2], [None, 0])
        k = Am2956(part, True)
        expect(part + '_CLK before the edge', k.step(dict(G=1, OE_n=0, D=0x96))[0], 0 ^ inv)
        expect(part + '_CLK after the edge', k.step(dict(G=0, OE_n=0, D=0x11))[0], 0x96 ^ inv)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    for _ in range(lines):
        print('%x %x %02x' % (int(rng.random() < 0.5), int(rng.random() < 0.3), rng.getrandbits(8)))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='2956', clk=''):
    clocked = clk == 'clk'
    name = 'am' + part + ('_clk' if clocked else '')
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip, bad = Am2956(part, clocked), 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s line %d: %s' % (name, n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                              for k in diff)))
    print('%s: %d lines, %d mismatches' % (name, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], *argv[4:6])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
