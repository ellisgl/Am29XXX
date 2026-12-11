#!/usr/bin/env python3
"""Reference model of the Am2915A, Am2916A and Am2917A three-state bus
transceivers, and of Am2915_CLK, Am2916_CLK and Am2917_CLK.

These are the Am2905, Am2906 and Am2907 (../../Am2905/tools/am2905_model.py,
whose stimulus, line order and clocked mode this reuses) with a three-state
bus driver: BUS_out = NOT D, driven while BE is LOW, and the receiver sees
that drive while it is on (else the pins, BUS_in). Written from the 1985 data
book function and parity tables.

Usage:
    am2915_model.py selftest [2915|2916|2917]
    am2915_model.py gen <lines> <seed>
    am2915_model.py check <stim> <trace> [2915|2916|2917] [clk]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2905', 'tools'))
import am2905_model as oc  # noqa: E402

FIELDS = oc.FIELDS
OUTS = 'BUS_out BUS_oe R R_oe ODD'.split()
STATE = oc.STATE
TRACE = OUTS + STATE
BASE = {'2915': '2905', '2916': '2906', '2917': '2907'}


class Am2915(oc.Am2905):
    def __init__(self, part='2915', clocked=False):
        super().__init__(BASE[part], clocked)

    def bus(self, s):
        oe = 1 - s['BE_n']
        out = ~self.d & 0xF
        return (out, oe), out if oe else s['BUS_in']

    def outputs(self, s):
        o = super().outputs(dict(s, BE_n=1))       # receiver and parity: BE only picks parity
        if self.part != '2905':
            o['ODD'] = oc.xnor4(self.q if s['BE_n'] else self.sel(s))
        (out, oe), _ = self.bus(s)
        o.update(BUS_out=out if oe else None, BUS_oe=oe)
        return o

    def step(self, s):
        if self.clocked:
            o = self.outputs(s)
            _, bus = self.bus(s)
            if not s['RLE_n']:
                self.q = bus
            self.d = self.sel(s)
        else:
            if s['DRCP'] and not self.drcp:
                self.d = self.sel(s)
            self.drcp = s['DRCP']
            if not s['RLE_n']:
                self.q = self.bus(s)[1]
            o = self.outputs(s)
        return [o[k] for k in OUTS] + [self.d, self.q]


def selftest(part='2915'):
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest %s: %s: got %s, want %s' % (part, what, got, want))

    a, b = Am2915(part), Am2915(part)
    pins = oc.pins
    a.step(pins(A=0b1010, B=0b0110, S=1))
    a.step(pins(A=0b1010, B=0b0110, S=1, DRCP=1))
    want = 0b1010 if part == '2917' else 0b0110
    o = dict(zip(TRACE, a.step(pins(BE_n=0, DRCP=1))))
    expect('bus driven inverted', (o['BUS_out'], o['BUS_oe']), (~want & 0xF, 1))
    o = dict(zip(TRACE, a.step(pins(BE_n=0, DRCP=1, RLE_n=0, BUS_in=0))))
    expect('own receiver sees its drive', o['R'], want)
    o = dict(zip(TRACE, b.step(pins(RLE_n=0, BUS_in=~want & 0xF))))
    expect('second transceiver receives', o['R'], want)
    if part != '2915':
        expect('parity check', b.outputs(pins())['ODD'], oc.xnor4(~want))
    print('selftest %s: %d errors' % (part, bad))
    return 1 if bad else 0


def check(stim_path, trace_path, part='2915', clk=''):
    clocked = clk == 'clk'
    name = 'am' + part + ('_clk' if clocked else '')
    stim = [dict(zip(FIELDS, v)) for v in oc.read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in oc.read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am2915(part, clocked)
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
        oc.gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], *argv[4:6])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
