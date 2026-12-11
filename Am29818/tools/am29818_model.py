#!/usr/bin/env python3
"""Reference model of the Am29818 SSR diagnostics / WCS pipeline register.

Written from the 1985 datasheet's function table, block diagram and shadow
register figure, separately from the RTL. The two clocks are independent:
each stimulus line says whether DCLK, PCLK, or both rise.

The selftest checks the function table rows and a diagnostics loop: two
chips in a serial ring scan a word in, transfer it to the pipeline, sample
the Y ports back and scan them out.

Usage:
    am29818_model.py selftest
    am29818_model.py gen <cycles> <seed>
    am29818_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'DCK PCK MODE SDI OEY_n D_in Y_in'.split()
OUTS = 'SDO D_out D_oe Y_out Y_oe'.split()
STATE = 'S P DOE'.split()
TRACE = OUTS + STATE
GATED = {'D_out': 'D_oe', 'Y_out': 'Y_oe'}


class Am29818:
    def __init__(self):
        self.s = 0          # shadow register
        self.p = 0          # pipeline register
        self.doe = 0        # D-port output enable flip-flop

    def ports(self, s):
        d = self.s if self.doe else s['D_in']
        y = s['Y_in'] if s['OEY_n'] else self.p
        return d, y

    def outputs(self, s):
        o = {'SDO': s['SDI'] if s['MODE'] else self.s >> 7,
             'D_out': self.s, 'D_oe': self.doe,
             'Y_out': self.p, 'Y_oe': 1 - s['OEY_n']}
        for k, oe in GATED.items():
            if not o[oe]:
                o[k] = None
        return o

    def clock(self, s):
        d, y = self.ports(s)
        ns, np_, ndoe = self.s, self.p, self.doe
        if s['DCK']:
            if not s['MODE']:
                ns = (self.s << 1 | s['SDI']) & 0xFF     # serial shift
            elif not s['SDI']:
                ns = y                                   # load from Y
            ndoe = s['MODE'] & s['SDI']                  # hold: drive D
        if s['PCK']:
            np_ = self.s if s['MODE'] else d
        self.s, self.p, self.doe = ns, np_, ndoe

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.s, self.p, self.doe]


def pins(**kw):
    s = dict(DCK=0, PCK=0, MODE=0, SDI=0, OEY_n=0, D_in=0, Y_in=0)
    s.update(kw)
    return s


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (what, got, want))

    c = Am29818()
    for b in (1, 0, 1, 1, 0, 0, 1, 0):                  # serial shift in 0xB2, MSB first
        expect('SDO = S7 (MODE LOW)', c.outputs(pins(SDI=b))['SDO'], c.s >> 7)
        c.step(pins(DCK=1, SDI=b))
    expect('serial shift', c.s, 0xB2)
    expect('D disabled', c.doe, 0)
    c.step(pins(PCK=1, D_in=0x5A))
    expect('normal load', c.p, 0x5A)
    c.step(pins(PCK=1, MODE=1, SDI=1))
    expect('pipeline from shadow', c.p, 0xB2)
    expect('SDO = SDI (MODE HIGH)', [c.outputs(pins(MODE=1, SDI=b))['SDO'] for b in (0, 1)], [0, 1])
    c.step(pins(DCK=1, MODE=1, SDI=1))
    expect('hold', c.s, 0xB2)
    expect('D enabled', c.outputs(pins())['D_out'], 0xB2)
    c.step(pins(PCK=1, D_in=0x00))                     # D driven by S: P <- S
    expect('D port is S while enabled', c.p, 0xB2)
    c.step(pins(DCK=1, MODE=1, SDI=0, OEY_n=1, Y_in=0x3C))
    expect('load from Y (external)', (c.s, c.doe), (0x3C, 0))
    c.step(pins(PCK=1, D_in=0x77))
    c.step(pins(DCK=1, MODE=1, SDI=0))
    expect('load from Y (pipeline)', c.s, 0x77)
    c.step(pins(DCK=1, PCK=1, MODE=1, SDI=0, OEY_n=0))  # both edges: old values cross
    expect('simultaneous', (c.s, c.p), (0x77, 0x77))

    # A two-chip ring: SDO of chip 0 feeds SDI of chip 1, SDO of chip 1 the
    # scan port. Scan 0x1234 in, transfer it to the pipelines, load the
    # shadows back from Y and scan out.
    ring = [Am29818(), Am29818()]
    word = 0x1234
    for k in range(16):
        bit = word >> (15 - k) & 1
        sdo0 = ring[0].outputs(pins(SDI=bit))['SDO']
        ring[0].step(pins(DCK=1, SDI=bit))
        ring[1].step(pins(DCK=1, SDI=sdo0))
    expect('ring scan in', (ring[0].s, ring[1].s), (0x34, 0x12))
    for c in ring:
        c.step(pins(PCK=1, MODE=1, SDI=1))
        c.step(pins(DCK=1, MODE=1, SDI=0))
    out = 0
    for k in range(16):
        sdo0 = ring[0].outputs(pins())['SDO']
        out = out << 1 | ring[1].outputs(pins(SDI=sdo0))['SDO']
        ring[1].step(pins(DCK=1, SDI=sdo0))
        ring[0].step(pins(DCK=1))
    expect('ring scan out', out, 0x1234)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        s = dict(DCK=int(rng.random() < 0.6), PCK=int(rng.random() < 0.6),
                 MODE=int(rng.random() < 0.5), SDI=rng.randrange(2),
                 OEY_n=int(rng.random() < 0.3), D_in=rng.getrandbits(8), Y_in=rng.getrandbits(8))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am29818: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip = Am29818()
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29818 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                            for k in diff)))
    print('am29818: %d cycles, %d mismatches' % (len(stim), bad))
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
