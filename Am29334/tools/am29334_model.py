#!/usr/bin/env python3
"""Reference model of the Am29334 64 x 18 four-port dual-access register file.

Written from the datasheet's pin and functional descriptions, separately
from the RTL. Each stimulus line is one static state of the inputs; the
model settles the chip in that state:
  - per side, the RAM address is the read address while WEC is HIGH and
    the write address while it is LOW;
  - a byte is written while WEC and its byte enable are LOW (bits 0-8 low
    byte, 9-17 high byte); when both sides write the same byte, side B wins
    (the datasheet says "undefined");
  - each side reads the word at its address after the writes (so a word
    being written reads as the data being written);
  - the output latch follows the read data while LE is HIGH and holds it
    while LE is LOW.

The same reading checks the clocked Am29334_CLK (../Am29334_CLK), one CLK
cycle per line.

Usage:
    am29334_model.py gen <cycles> <seed>
    am29334_model.py check <stim> <trace>
Stimulus (hex): ARA AWA ARB AWB DA DB WEAC_n WEAL_n WEAH_n WEBC_n WEBL_n
                WEBH_n LEA LEB OEA_n OEB_n
Trace (hex):    YA YA_oe YB YB_oe | M0 .. M63 (the RAM after the line)
"""
import random
import sys

FIELDS = ('ARA AWA ARB AWB DA DB WEAC_n WEAL_n WEAH_n WEBC_n WEBL_n WEBH_n '
          'LEA LEB OEA_n OEB_n').split()
BYTE = (0x1FF, 0x3FE00)      # low byte bits 0-8, high byte bits 9-17


class Am29334:
    def __init__(self):
        self.mem = [0] * 64
        self.ya = 0
        self.yb = 0

    def step(self, s):
        sides = []
        for x in ('A', 'B'):
            wec = s['WE%sC_n' % x]
            addr = s['AR' + x] if wec else s['AW' + x]
            en = [not wec and not s['WE%sL_n' % x], not wec and not s['WE%sH_n' % x]]
            sides.append((addr, en, s['D' + x]))
        for addr, en, d in sides:              # A first, then B: B wins
            for k in range(2):
                if en[k]:
                    self.mem[addr] = (self.mem[addr] & ~BYTE[k]) | (d & BYTE[k])
        if s['LEA']:
            self.ya = self.mem[sides[0][0]]
        if s['LEB']:
            self.yb = self.mem[sides[1][0]]
        return dict(YA=self.ya, YA_oe=int(not s['OEA_n']), YB=self.yb,
                    YB_oe=int(not s['OEB_n']), M=list(self.mem))


def gen(cycles, seed):
    rng = random.Random(seed)
    hot = [rng.randrange(64) for _ in range(6)]     # a few busy words
    addr = lambda: rng.choice(hot) if rng.random() < 0.5 else rng.randrange(64)
    phase = 0
    for _ in range(cycles):
        s = {f: 0 for f in FIELDS}
        for f in ('ARA', 'AWA', 'ARB', 'AWB'):
            s[f] = addr()
        s['DA'], s['DB'] = rng.getrandbits(18), rng.getrandbits(18)
        if rng.random() < 0.5:
            # Figure 2: CP = WEC = LE; read in the HIGH half, write in the LOW.
            phase ^= 1
            for x in 'AB':
                s['WE%sC_n' % x] = phase
                s['LE' + x] = phase
                s['WE%sL_n' % x] = int(phase or rng.random() < 0.2)
                s['WE%sH_n' % x] = int(phase or rng.random() < 0.2)
        else:
            for f in ('WEAC_n', 'WEAL_n', 'WEAH_n', 'WEBC_n', 'WEBL_n', 'WEBH_n', 'LEA', 'LEB'):
                s[f] = int(rng.random() < 0.6)
        s['OEA_n'], s['OEB_n'] = int(rng.random() < 0.2), int(rng.random() < 0.2)
        print(' '.join('%x' % s[f] for f in FIELDS))


def check(stim_path, trace_path, tag='am29334'):
    with open(stim_path) as fh:
        stim = [dict(zip(FIELDS, [int(v, 16) for v in ln.split()])) for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    chip = Am29334()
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
                k = diff[0]
                if k == 'M':
                    w = next(i for i in range(64) if want['M'][i] != got['M'][i])
                    print('%s cycle %d: M%d want %05x got %x' % (tag, n, w, want['M'][w], got['M'][w]))
                else:
                    print('%s cycle %d: %s want %x got %x' % (tag, n, k, want[k], got[k]))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], argv[4] if len(argv) > 4 else 'am29334')
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
