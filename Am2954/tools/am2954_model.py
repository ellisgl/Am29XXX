#!/usr/bin/env python3
"""Reference model of the Am2954 and Am2955 octal registers with three-state
outputs, from the 1985 data book function table, separately from the RTL.
The Am2955 inverts: Y = NOT D after the clock.

Usage:
    am2954_model.py selftest
    am2954_model.py gen <cycles> <seed>
    am2954_model.py check <stim> <trace> [2954|2955]
"""
import random
import sys

FIELDS = 'OE_n D'.split()
OUTS = 'Y Y_oe'.split()
TRACE = OUTS + ['Q']


class Am2954:
    def __init__(self, part='2954'):
        self.inv = 0xFF if part == '2955' else 0
        self.q = 0

    def outputs(self, s):
        oe = 1 - s['OE_n']
        return dict(Y=self.q ^ self.inv if oe else None, Y_oe=oe)

    def step(self, s):
        o = self.outputs(s)
        self.q = s['D']
        return [o[k] for k in OUTS] + [self.q]


def selftest():
    bad = 0
    for part, want in (('2954', 0xA5), ('2955', 0x5A)):
        c = Am2954(part)
        c.step(dict(OE_n=1, D=0xA5))
        for s, w in ((dict(OE_n=0), dict(Y=want, Y_oe=1)), (dict(OE_n=1), dict(Y=None, Y_oe=0))):
            if c.outputs(s) != w:
                bad += 1
                print('selftest %s: got %s, want %s' % (part, c.outputs(s), w))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        print('%x %02x' % (int(rng.random() < 0.3), rng.getrandbits(8)))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='2954'):
    name = 'am' + part
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip, bad = Am2954(part), 0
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
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], *argv[4:5])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
