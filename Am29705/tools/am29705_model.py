#!/usr/bin/env python3
"""Reference model of the Am29705 16-word by 4-bit two-port RAM.

Written from the 1983 data book's pin definitions and function tables,
separately from the RTL. Each stimulus line is one static state of the
inputs; the model settles the chip in that state:
  - while WE1 and WE2 are both LOW, the word at the B address takes D;
  - each port reads the word at its address after the write (so a word
    being written reads as the data being written, on both ports);
  - A-LO LOW forces the A latch LOW; otherwise each latch follows its port
    while LE is HIGH and holds while LE is LOW.

The same reading checks the clocked Am29705_CLK (../Am29705_CLK), one CLK
cycle per line. The selftest runs the edge-triggered connection of the
datasheet (WE1 = LE = clock) as a two-address register file.

Usage:
    am29705_model.py selftest
    am29705_model.py gen <cycles> <seed>
    am29705_model.py check <stim> <trace> [tag]
Stimulus (hex): A B D WE1_n WE2_n LE ALO_n OEA_n OEB_n
Trace (hex):    YA YA_oe YB YB_oe | M0 .. M15 (the RAM after the line)
"""
import random
import sys

FIELDS = 'A B D WE1_n WE2_n LE ALO_n OEA_n OEB_n'.split()


class Am29705:
    def __init__(self):
        self.mem = [0] * 16
        self.ya = 0
        self.yb = 0

    def step(self, s):
        if not s['WE1_n'] and not s['WE2_n']:
            self.mem[s['B']] = s['D']
        if not s['ALO_n']:
            self.ya = 0
        elif s['LE']:
            self.ya = self.mem[s['A']]
        if s['LE']:
            self.yb = self.mem[s['B']]
        return dict(YA=self.ya, YA_oe=int(not s['OEA_n']), YB=self.yb,
                    YB_oe=int(not s['OEB_n']), M=list(self.mem))


def pins(**kw):
    s = dict(A=0, B=0, D=0, WE1_n=1, WE2_n=1, LE=1, ALO_n=1, OEA_n=0, OEB_n=0)
    s.update(kw)
    return s


def selftest():
    """Edge-triggered use (WE1 = LE = CLK, WE2 = write enable): each clock,
    read A and B in the HIGH half, write the B word in the LOW half with the
    latched ports held, as an Am2901-style register file would."""
    rng = random.Random(3)
    chip, ref, bad = Am29705(), [0] * 16, 0
    for n in range(5000):
        a, b, we2 = rng.randrange(16), rng.randrange(16), rng.randrange(2)
        o = chip.step(pins(A=a, B=b, WE1_n=1, LE=1))        # clock HIGH: read
        if (o['YA'], o['YB']) != (ref[a], ref[b]):
            bad += 1
            if bad <= 5:
                print('selftest %d: read %x %x, want %x %x' % (n, o['YA'], o['YB'], ref[a], ref[b]))
        d = (o['YA'] + o['YB'] + 1) & 15                      # a little ALU
        o2 = chip.step(pins(A=a, B=b, D=d, WE1_n=0, WE2_n=1 - we2, LE=0))   # clock LOW: write
        if (o2['YA'], o2['YB']) != (o['YA'], o['YB']):
            bad += 1
            print('selftest %d: latches moved during the write' % n)
        if we2:
            ref[b] = d
    c = Am29705()
    c.step(pins(A=3, B=3, D=9, WE1_n=0, WE2_n=0))
    o = c.step(pins(A=3, B=3, ALO_n=0))
    o2 = c.step(pins(A=3, B=3, LE=0))
    if (o['YA'], o2['YA'], o2['YB']) != (0, 0, 9):
        bad += 1
        print('selftest: A-LO: got %x then %x' % (o['YA'], o2['YA']))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    phase = 0
    for _ in range(cycles):
        s = dict(A=rng.randrange(16), B=rng.randrange(16), D=rng.getrandbits(4))
        if rng.random() < 0.5:                  # WE1 = LE = clock
            phase ^= 1
            s.update(WE1_n=phase, LE=phase, WE2_n=int(rng.random() < 0.3))
        else:
            s.update(WE1_n=int(rng.random() < 0.5), WE2_n=int(rng.random() < 0.5),
                     LE=int(rng.random() < 0.6))
        s.update(ALO_n=int(rng.random() > 0.1), OEA_n=int(rng.random() < 0.2),
                 OEB_n=int(rng.random() < 0.2))
        print(' '.join('%x' % s[f] for f in FIELDS))


def check(stim_path, trace_path, tag='am29705'):
    with open(stim_path) as fh:
        stim = [dict(zip(FIELDS, [int(v, 16) for v in ln.split()])) for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    chip = Am29705()
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = chip.step(s)
        head, mem = tl.split('|')
        h = [int(v, 16) if 'x' not in v and 'z' not in v else -1 for v in head.split()]
        m = [int(v, 16) if 'x' not in v else -1 for v in mem.split()]
        got = dict(YA=h[0], YA_oe=h[1], YB=h[2], YB_oe=h[3], M=m)
        diff = [k for k in ('YA', 'YA_oe', 'YB', 'YB_oe', 'M') if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s cycle %d: %s' % (tag, n, ', '.join('%s want %s got %s' % (k, want[k], got[k])
                                                           for k in diff)))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], argv[4] if len(argv) > 4 else 'am29705')
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
