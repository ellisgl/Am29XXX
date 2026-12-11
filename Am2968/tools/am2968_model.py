#!/usr/bin/env python3
"""Reference model of the Am2968 dynamic memory controller.

Written from the 1985 data book (pin description, Table 1 and the Address,
RAS and CAS Output Function Tables), separately from the RTL. Readings are in
docs/datasheet-notes.md.

The Am2968 has no clock: each stimulus line is one settled state. The
testbench changes the inputs in a fixed order: a closing LE first, then the
other inputs, then an opening LE, then RASI (whose falling edge steps the
refresh counters with the line's mode). Am2968_CLK (clocked=True) instead
loads the latches and steps the counters on its CLK, and the trace follows
that edge.

Usage:
    am2968_model.py selftest
    am2968_model.py gen <lines> <seed>
    am2968_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'A SEL LE MSEL CS_n OE_n MC RASI CASI'.split()
OUTS = 'Q RAS_n CAS_n OUT_oe'.split()
STATE = 'ROWL COLL BANKL ROWC COLC BANKC'.split()
TRACE = OUTS + STATE


def decode(b):
    return ~(1 << b) & 0xF


class Am2968:
    def __init__(self, clocked=False):
        self.clocked = clocked
        self.r = dict.fromkeys(STATE, 0)
        self.rasi = 0                   # RASI before this line (or the last edge)

    def latch(self, s):
        if s['LE']:
            self.r.update(ROWL=s['A'] & 0x1FF, COLL=s['A'] >> 9, BANKL=s['SEL'])

    def count(self, mc):
        g = self.r
        if mc == 0:
            g['ROWC'] = (g['ROWC'] + 1) & 0x1FF
        elif mc == 1:
            row_end, col_end = g['ROWC'] == 0x1FF, g['COLC'] == 0x1FF
            g['ROWC'] = (g['ROWC'] + 1) & 0x1FF
            if row_end:
                g['COLC'] = (g['COLC'] + 1) & 0x1FF
                if col_end:
                    g['BANKC'] = (g['BANKC'] + 1) & 3
        elif mc == 3:
            g.update(ROWC=0, COLC=0, BANKC=0)

    def outputs(self, s):
        g, mc, cs = self.r, s['MC'], s['CS_n']
        if mc == 0:
            q = g['ROWC']
        elif mc == 1:
            q = g['COLC'] if s['MSEL'] else g['ROWC']
        elif mc == 2:
            q = 0 if cs else g['COLL'] if s['MSEL'] else g['ROWL']
        else:
            q = 0
        if not s['RASI']:
            ras = 0xF
        elif mc != 2:
            ras = 0
        else:
            ras = 0xF if cs else decode(g['BANKL'])
        if not s['CASI']:
            cas = 0xF
        elif mc == 1:
            cas = decode(g['BANKC'])
        elif mc == 2 and not cs:
            cas = decode(g['BANKL'])
        else:
            cas = 0xF
        oe = 1 - s['OE_n']
        return dict(Q=q if oe else None, RAS_n=ras if oe else None, CAS_n=cas if oe else None,
                    OUT_oe=oe)

    def step(self, s):
        if self.clocked:                # outputs before the CLK edge, then the edge
            o = self.outputs(s)
            if self.rasi and not s['RASI']:
                self.count(s['MC'])
            self.rasi = s['RASI']
            self.latch(s)
        else:                           # settle: latches, then RASI's edge, then outputs
            self.latch(s)
            if self.rasi and not s['RASI']:
                self.count(s['MC'])
            self.rasi = s['RASI']
            o = self.outputs(s)
        return [o[k] for k in OUTS] + [self.r[k] for k in STATE]


def pins(**kw):
    s = dict(A=0, SEL=0, LE=0, MSEL=0, CS_n=0, OE_n=0, MC=2, RASI=0, CASI=0)
    s.update(kw)
    return s


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (what, got, want))

    c = Am2968()
    # a read/write cycle: latch the address, row out, RAS, column out, CAS
    c.step(pins(A=0x2ABCD, SEL=2, LE=1))
    o = dict(zip(TRACE, c.step(pins(A=0x12345, SEL=1))))      # latched: new A ignored
    expect('row address', o['Q'], 0x2ABCD & 0x1FF)
    o = dict(zip(TRACE, c.step(pins(RASI=1))))
    expect('RAS bank 2', o['RAS_n'], 0b1011)
    o = dict(zip(TRACE, c.step(pins(RASI=1, MSEL=1, CASI=1))))
    expect('column + CAS', (o['Q'], o['CAS_n']), (0x2ABCD >> 9, 0b1011))
    expect('CS HIGH blocks R/W', c.outputs(pins(RASI=1, CASI=1, CS_n=1, MSEL=1)),
           dict(Q=0, RAS_n=0xF, CAS_n=0xF, OUT_oe=1))
    # clear, then refresh without scrubbing: all RAS, no CAS, the row counts
    c.step(pins(MC=3, RASI=1))
    c.step(pins(MC=3, RASI=0))
    for k in range(5):
        o = dict(zip(TRACE, c.step(pins(MC=0, RASI=1, CASI=1))))
        expect('refresh row %d' % k, (o['Q'], o['RAS_n'], o['CAS_n']), (k, 0, 0xF))
        c.step(pins(MC=0, RASI=0))
    # scrubbing: the bank counter picks CAS; column counts when the row wraps
    c.step(pins(MC=3, RASI=1))
    c.step(pins(MC=3, RASI=0))
    for _ in range(512 * 512):
        c.count(1)
    o = dict(zip(TRACE, c.step(pins(MC=1, RASI=1, CASI=1, MSEL=1))))
    expect('scrub after a full bank', (o['ROWC'], o['COLC'], o['BANKC'], o['CAS_n']),
           (0, 0, 1, 0b1101))
    c.count(1)
    expect('row first', (c.r['ROWC'], c.r['COLC']), (1, 0))
    expect('OE HIGH', c.outputs(pins(OE_n=1))['OUT_oe'], 0)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    s = pins()
    for k in range(min(40, lines)):     # scrub through the testbench's bank wrap first
        s = pins(MC=1, RASI=k & 1, CASI=k & 1, MSEL=k >> 1 & 1)
        print(' '.join('%x' % s[f] for f in FIELDS))
    for _ in range(lines - min(40, lines)):
        s = dict(s)
        x = rng.random()
        if x < 0.4:
            s['RASI'] ^= 1
        elif x < 0.55:
            s['CASI'] ^= 1
        elif x < 0.65:
            s['MSEL'] ^= 1
        elif x < 0.75:
            s['LE'] ^= 1
            s['A'], s['SEL'] = rng.getrandbits(18), rng.randrange(4)
        elif x < 0.85:
            s['MC'] = 3 if rng.random() < 0.02 else rng.choice((0, 1, 1, 1, 2, 2))
        elif x < 0.9:
            s['CS_n'] ^= 1
        elif x < 0.93:
            s['OE_n'] = int(rng.random() < 0.3)
        else:
            s['A'], s['SEL'] = rng.getrandbits(18), rng.randrange(4)
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, clocked=False, name='am2968'):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am2968(clocked)
    chip.r.update(ROWC=0x1F0, COLC=0x1FF)   # the testbench's start: a bank wrap is near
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


def main(argv, clocked=False, name='am2968'):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], clocked, name)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
