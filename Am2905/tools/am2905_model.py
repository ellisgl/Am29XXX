#!/usr/bin/env python3
"""Reference model of the Am2905, Am2906 and Am2907 bus transceivers, and of
their clocked parts Am2905_CLK, Am2906_CLK and Am2907_CLK.

Written from the 1985 data book function tables, pin descriptions and
parity output tables, separately from the RTL. Readings are in
docs/datasheet-notes.md.

The bus is open collector: BUS_low is the lines this chip pulls LOW (driver
enabled and a 1 in the driver register), and the receiver sees the lines
(BUS_in) wired-AND this chip's drive.

The latch parts have no clock for the receiver: each line is one settled
state, reached in the testbench's order (a closing RLE first, then the data
and enables, then an opening RLE, then DRCP, whose rising edge loads the
driver register). The clocked parts (clocked=True) take one DRCP edge per
line: outputs before it, state after it; the receiver register then loads the
bus as it was before the edge.

Usage:
    am2905_model.py selftest [2905|2906|2907]
    am2905_model.py gen <lines> <seed>
    am2905_model.py check <stim> <trace> [2905|2906|2907] [clk]
"""
import random
import sys

FIELDS = 'A B S BE_n RLE_n OE_n DRCP BUS_in'.split()
OUTS = 'BUS_low R R_oe ODD'.split()
STATE = 'D Q'.split()
TRACE = OUTS + STATE


def xor4(x):
    """ODD: the parity table's I0 ^ I1 ^ I2 ^ I3, confirmed by the block
    diagram's gate tree."""
    return bin(x & 0xF).count('1') % 2


class Am2905:
    def __init__(self, part='2905', clocked=False):
        self.part, self.clocked = part, clocked
        self.d = self.q = 0
        self.drcp = 0

    def sel(self, s):
        if self.part == '2907':
            return s['A']
        return s['B'] if s['S'] else s['A']

    def bus(self, s):
        low = 0 if s['BE_n'] else self.d
        return low, s['BUS_in'] & ~low & 0xF

    def outputs(self, s):
        low, _ = self.bus(s)
        r = ~self.q & 0xF
        oe = 1 if self.part == '2906' else 1 - s['OE_n']
        odd = None
        if self.part != '2905':
            odd = xor4(self.q if s['BE_n'] else self.sel(s))
        return dict(BUS_low=low, R=r if oe else None, R_oe=oe, ODD=odd)

    def step(self, s):
        if self.clocked:                # one DRCP edge per line
            o = self.outputs(s)
            _, bus = self.bus(s)
            if not s['RLE_n']:
                self.q = bus
            self.d = self.sel(s)
        else:                           # settle: DRCP's edge, then the open latch follows
            if s['DRCP'] and not self.drcp:
                self.d = self.sel(s)
            self.drcp = s['DRCP']
            if not s['RLE_n']:
                self.q = self.bus(s)[1]
            o = self.outputs(s)
        return [o[k] for k in OUTS] + [self.d, self.q]


def pins(**kw):
    s = dict(A=0, B=0, S=0, BE_n=1, RLE_n=1, OE_n=0, DRCP=0, BUS_in=0xF)
    s.update(kw)
    return s


def selftest(part='2905'):
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest %s: %s: got %s, want %s' % (part, what, got, want))

    a, b = Am2905(part), Am2905(part)              # two transceivers on one bus
    a.step(pins(A=0b1010, B=0b0110, S=1, DRCP=0))
    a.step(pins(A=0b1010, B=0b0110, S=1, DRCP=1))
    want = 0b1010 if part == '2907' else 0b0110
    expect('driver register', a.d, want)
    o = dict(zip(TRACE, a.step(pins(BE_n=0, DRCP=1))))
    expect('bus pulled LOW where D is 1', o['BUS_low'], want)
    line = 0xF & ~o['BUS_low']
    o = dict(zip(TRACE, b.step(pins(RLE_n=0, BUS_in=line))))
    expect('receiver: non-inverted end to end', o['R'], want)
    o = dict(zip(TRACE, b.step(pins(RLE_n=1, BUS_in=0xF))))
    expect('receiver latched', o['R'], want)
    if part != '2906':
        expect('OE HIGH', b.outputs(pins(OE_n=1))['R'], None)
    if part != '2905':
        expect('parity check (BE HIGH)', b.outputs(pins())['ODD'], xor4(~want))
        expect('parity generate (BE LOW)', b.outputs(pins(BE_n=0, A=0b0111, B=0b0111))['ODD'], 1)
        expect('ODD of 0000 is 0 (XOR)', b.outputs(pins(BE_n=0))['ODD'], 0)
    print('selftest %s: %d errors' % (part, bad))
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    s = pins()
    for _ in range(lines):
        s = dict(s)
        x = rng.random()
        if x < 0.3:
            s['DRCP'] ^= 1
        elif x < 0.5:
            s['RLE_n'] ^= 1
        elif x < 0.65:
            s['BE_n'] ^= 1
        elif x < 0.75:
            s['BUS_in'] = rng.choice((0xF, 0xF, rng.getrandbits(4)))
        elif x < 0.8:
            s['OE_n'] = int(rng.random() < 0.3)
        elif x < 0.85:
            s['S'] ^= 1
        else:
            s['A'], s['B'] = rng.getrandbits(4), rng.getrandbits(4)
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='2905', clk=''):
    clocked = clk == 'clk'
    name = 'am' + part + ('_clk' if clocked else '')
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am2905(part, clocked)
    bad = 0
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
        return selftest(*argv[2:3])
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], *argv[4:6])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
