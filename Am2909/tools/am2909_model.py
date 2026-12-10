#!/usr/bin/env python3
"""Reference model of the Am2909A (and Am2911A) microprogram sequencer slice.

Written from the Am2909A/Am2911A datasheet (docs/Am2909A-2911A_1985-databook.pdf,
AMD 1985 databook pp. 5-93..5-108) independently of the RTL. The RTL keeps the
stack as a 4-word file and a pointer. This model keeps it as the list
STK0..STK3 that Figure 3 draws, and rotates it. The selftest replays every
row of Figure 3.

Usage:
    am2909_model.py selftest
    am2909_model.py gen CYCLES SEED [2911] > stim.txt     (one slice)
    am2909_model.py check stim.txt trace.txt [2911]
    am2909_model.py cgen CYCLES SEED [2911] > stim.txt    (three slices, 12 bits)
    am2909_model.py ccheck stim.txt trace.txt [2911]

With 2911 the generator ties OR to 0 and R to D, as the Am2911A does inside.

Stimulus lines (hex): S FE_n PUP RE_n R D ORI ZERO_n OE_n CN
    (S is {S1,S0}; R, D, ORI are 4 bits for one slice, 12 for the cascade)
Trace lines (hex), written by tb/tb_am2909*.v:
    Y Y_oe CN4 uPC AR STK0 STK1 STK2 STK3
  Y, Y_oe and CN4 are sampled before the rising edge of CP (CN4 is CN12 for
  the cascade); the registers after it.
"""
import random
import sys

# Figure 2: address selection, {S1,S0} -> source.
SELECT = {0: 'uPC', 1: 'AR', 2: 'STK0', 3: 'D'}

# Figure 2: synchronous stack control, (FE_n, PUP) -> change.
STACK = {(1, 0): 'none', (1, 1): 'none', (0, 1): 'push', (0, 0): 'pop'}

# Figure 3, transcribed: (S1 S0 FE PUP) -> next uPC, REG, STK0..3, Y.
# X entries are listed for both values. J = uPC, K = AR, Ra..Rd = STK0..3,
# Cn = HIGH.
FIG3 = {
    'LLLL': ('J+1', 'K', 'Rb', 'Rc', 'Rd', 'Ra', 'J'),
    'LLLH': ('J+1', 'K', 'J', 'Ra', 'Rb', 'Rc', 'J'),
    'LLHX': ('J+1', 'K', 'Ra', 'Rb', 'Rc', 'Rd', 'J'),
    'LHLL': ('K+1', 'K', 'Rb', 'Rc', 'Rd', 'Ra', 'K'),
    'LHLH': ('K+1', 'K', 'J', 'Ra', 'Rb', 'Rc', 'K'),
    'LHHX': ('K+1', 'K', 'Ra', 'Rb', 'Rc', 'Rd', 'K'),
    'HLLL': ('Ra+1', 'K', 'Rb', 'Rc', 'Rd', 'Ra', 'Ra'),
    'HLLH': ('Ra+1', 'K', 'J', 'Ra', 'Rb', 'Rc', 'Ra'),
    'HLHX': ('Ra+1', 'K', 'Ra', 'Rb', 'Rc', 'Rd', 'Ra'),
    'HHLL': ('D+1', 'K', 'Rb', 'Rc', 'Rd', 'Ra', 'D'),
    'HHLH': ('D+1', 'K', 'J', 'Ra', 'Rb', 'Rc', 'D'),
    'HHHX': ('D+1', 'K', 'Ra', 'Rb', 'Rc', 'Rd', 'D'),
}


class Seq:
    """One slice, or a cascade of slices treated as one wide word: the slices
    share S, FE, PUP and RE, and the carry ripples through the incrementer,
    so an n-slice array behaves exactly as one n*4-bit sequencer."""

    def __init__(self, width=4):
        self.w = width
        self.mask = (1 << width) - 1
        self.upc = 0
        self.ar = 0
        self.stk = [0, 0, 0, 0]          # STK0 .. STK3

    def cycle(self, s, fe_n, pup, re_n, r, d, ori, zero_n, oe_n, cn):
        src = {'uPC': self.upc, 'AR': self.ar, 'STK0': self.stk[0], 'D': d}[SELECT[s]]
        # Output control: ZERO LOW wins, else the source OR'ed with ORi.
        y = (src | ori) if zero_n else 0
        # Incrementer: Y + Cn, carry out of the top.
        total = y + cn
        out = dict(Y=y, Y_oe=1 - oe_n, CN4=total >> self.w)
        # Clock edge.
        act = STACK[(fe_n, pup)]
        if act == 'push':
            self.stk = [self.upc] + self.stk[:3]
        elif act == 'pop':
            self.stk = self.stk[1:] + self.stk[:1]
        if not re_n:
            self.ar = r
        self.upc = total & self.mask
        out.update(uPC=self.upc, AR=self.ar, STK0=self.stk[0], STK1=self.stk[1],
                   STK2=self.stk[2], STK3=self.stk[3])
        return out


PART = 'am2909'   # label in check output; the Am2911 wrapper sets it

KEYS = ('Y', 'Y_oe', 'CN4', 'uPC', 'AR', 'STK0', 'STK1', 'STK2', 'STK3')


def selftest():
    errs = 0
    v = dict(J=0x1, K=0x4, Ra=0x7, Rb=0x8, Rc=0x9, Rd=0xA, D=0xC)

    def val(sym):
        base, plus = (sym[:-2], 1) if sym.endswith('+1') else (sym, 0)
        return v[base] + plus

    for code, row in FIG3.items():
        for x in (0, 1):
            bits = [{'L': 0, 'H': 1, 'X': x}[ch] for ch in code]
            s1, s0, fe, pup = bits
            m = Seq()
            m.upc, m.ar = v['J'], v['K']
            m.stk = [v['Ra'], v['Rb'], v['Rc'], v['Rd']]
            o = m.cycle((s1 << 1) | s0, fe, pup, 1, 0, v['D'], 0, 1, 0, 1)
            got = (o['uPC'], o['AR'], o['STK0'], o['STK1'], o['STK2'], o['STK3'], o['Y'])
            want = tuple(val(sym) for sym in row)
            if got != want:
                errs += 1
                print('selftest: Figure 3 row %s (X=%d): want %s got %s' % (code, x, want, got))
    # Output control table: OE, ZERO and OR.
    m = Seq()
    m.upc = 0x5
    for zero_n in (0, 1):
        for ori in range(16):
            o = m.cycle(0, 1, 0, 1, 0, 0, ori, zero_n, 0, 0)
            m.upc = 0x5
            want = (0x5 | ori) if zero_n else 0
            if o['Y'] != want:
                errs += 1
                print('selftest: output control zero=%d or=%x' % (zero_n, ori))
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, nbits, am2911):
    rng = random.Random(seed)
    top = (1 << nbits) - 1
    for _ in range(cycles):
        d = rng.randrange(top + 1)
        r = d if am2911 else rng.randrange(top + 1)
        ori = 0 if am2911 else (rng.randrange(top + 1) if rng.random() < 0.2 else 0)
        v = [rng.randrange(4), int(rng.random() < 0.4), rng.randrange(2),
             int(rng.random() < 0.6), r, d, ori, int(rng.random() < 0.93),
             int(rng.random() < 0.15), int(rng.random() < 0.85)]
        print(' '.join('%x' % x for x in v))


def check(stim_path, trace_path, nbits):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = PART if nbits == 4 else PART + ' cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    m = Seq(nbits)
    bad = 0
    for n, (sl, tl) in enumerate(zip(stim, trace)):
        want = m.cycle(*[int(x, 16) for x in sl.split()])
        got = dict(zip(KEYS, [int(x, 16) for x in tl.split()]))
        diff = [k for k in KEYS if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s cycle %d: %s want %s got %s   stim: %s' % (
                    tag, n, diff[0], hex(want[diff[0]]), hex(got[diff[0]]), sl.strip()))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    am2911 = argv[-1] == '2911'
    if cmd == 'selftest':
        return selftest()
    if cmd in ('gen', 'cgen'):
        gen(int(argv[2]), int(argv[3]), 4 if cmd == 'gen' else 12, am2911)
        return 0
    if cmd in ('check', 'ccheck'):
        return check(argv[2], argv[3], 4 if cmd == 'check' else 12)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
