#!/usr/bin/env python3
"""Reference model of the Am29520 and Am29521 multilevel pipeline registers.

Written from the 1985 data book: Figure 1 (register moves per instruction)
and Figure 3 (the S1 S0 output coding), separately from the RTL.

Usage:
    am29520_model.py selftest [520|521]
    am29520_model.py gen <cycles> <seed>
    am29520_model.py check <stim> <trace> [520|521]
"""
import random
import sys

FIELDS = 'I D S OE_n'.split()
OUTS = 'Y Y_oe'.split()
STATE = 'A1 A2 B1 B2'.split()
TRACE = OUTS + STATE


class Am29520:
    def __init__(self, part='520'):
        self.part = part
        self.r = dict.fromkeys(STATE, 0)

    def outputs(self, s):
        g = self.r
        y = [g['B2'], g['B1'], g['A2'], g['A1']][s['S']]
        return dict(Y=y if not s['OE_n'] else None, Y_oe=1 - s['OE_n'])

    def clock(self, s):
        g, d, i = self.r, s['D'], s['I']
        if i == 0:
            g.update(A1=d, A2=g['A1'], B1=g['A2'], B2=g['B1'])
        elif i == 1:
            g.update(B1=d, B2=g['B1'] if self.part == '520' else g['B2'])
        elif i == 2:
            g.update(A1=d, A2=g['A1'] if self.part == '520' else g['A2'])

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.r[k] for k in STATE]


def selftest(part='520'):
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest %s: %s: got %s, want %s' % (part, what, got, want))

    c = Am29520(part)
    # Figure 3: four samples with I = 0, read back B2, B1, A2, A1 as S = 0..3
    for k in range(1, 5):
        c.step(dict(I=0, D=k, S=0, OE_n=0))
    expect('figure 3', [c.outputs(dict(S=s, OE_n=0))['Y'] for s in range(4)], [1, 2, 3, 4])
    c.step(dict(I=2, D=9, S=0, OE_n=0))
    expect('I=2', [c.r[k] for k in STATE], [9, 4, 2, 1] if part == '520' else [9, 3, 2, 1])
    c.step(dict(I=1, D=7, S=0, OE_n=0))
    expect('I=1', [c.r[k] for k in STATE], [9, 4, 7, 2] if part == '520' else [9, 3, 7, 1])
    c.step(dict(I=3, D=5, S=0, OE_n=0))
    expect('hold', [c.r[k] for k in STATE], [9, 4, 7, 2] if part == '520' else [9, 3, 7, 1])
    expect('OE', c.outputs(dict(S=0, OE_n=1)), dict(Y=None, Y_oe=0))
    print('selftest %s: %d errors' % (part, bad))
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        s = dict(I=rng.randrange(4), D=rng.getrandbits(8), S=rng.randrange(4),
                 OE_n=int(rng.random() < 0.2))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='520'):
    name = 'am29' + part
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am29520(part)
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
        return selftest(*argv[2:3])
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], *argv[4:5])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
