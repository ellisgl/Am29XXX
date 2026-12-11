#!/usr/bin/env python3
"""Reference model of the Am2950, Am2951, Am2952 and Am2953 eight-bit
bidirectional I/O ports, and of Am2950_CLK and Am2951_CLK, from the 1985 data
book register, output and flag tables, separately from the RTL.

R loads from the A bus and drives B; S loads from B and drives A. A register
loading from a bus the chip drives sees that drive. The Am2951 and Am2953
invert their outputs; the Am2952 and Am2953 have no flags.

One stimulus line is one step. In the latch-free base parts each of CPR, CPS,
CLRR and CLRS is a pulse bit: the testbench raises the clocks first, then the
clears, so a flag set and cleared in one line ends clear (the flag table's
clear row has CP as don't-care). In the _CLK parts every line is one CLK
edge: CER and CES enable the loads, CPR and CPS are not pins, and CLRR and
CLRS are levels, a flag clearing at the edge where its CLR is first HIGH.

Usage:
    am2950_model.py selftest
    am2950_model.py gen <lines> <seed>
    am2950_model.py check <stim> <trace> [2950|2951|2952|2953] [clk]
"""
import random
import sys

FIELDS = 'CPR CPS CLRR CLRS CER_n CES_n OEBR_n OEAS_n A_in B_in'.split()
OUTS = 'A_out A_oe B_out B_oe FR FS'.split()
STATE = 'R S FRq FSq'.split()
TRACE = OUTS + STATE


class Am2950:
    def __init__(self, part='2950', clocked=False):
        self.part = part
        self.flags = part in ('2950', '2951')
        self.inv = 0xFF if part in ('2951', '2953') else 0
        self.clocked = clocked
        self.r = self.s = 0
        self.fr = self.fs = 0
        self.clrr = self.clrs = 0          # _CLK: CLR at the previous edge

    def outputs(self, s):
        aoe, boe = 1 - s['OEAS_n'], 1 - s['OEBR_n']
        a, b = self.s ^ self.inv, self.r ^ self.inv
        o = dict(A_out=a if aoe else None, A_oe=aoe, B_out=b if boe else None, B_oe=boe,
                 FR=self.fr if self.flags else None, FS=self.fs if self.flags else None)
        return o

    def buses(self, s):
        a = self.s ^ self.inv if not s['OEAS_n'] else s['A_in']
        b = self.r ^ self.inv if not s['OEBR_n'] else s['B_in']
        return a, b

    def step(self, s):
        o = self.outputs(s)
        a, b = self.buses(s)
        ldr = not s['CER_n'] and (self.clocked or s['CPR'])
        lds = not s['CES_n'] and (self.clocked or s['CPS'])
        if ldr:
            self.r = a
        if lds:
            self.s = b
        if self.clocked:
            clr_r, clr_s = s['CLRR'] and not self.clrr, s['CLRS'] and not self.clrs
            self.clrr, self.clrs = s['CLRR'], s['CLRS']
        else:
            clr_r, clr_s = s['CLRR'], s['CLRS']
        self.fr = 0 if clr_r else 1 if ldr else self.fr
        self.fs = 0 if clr_s else 1 if lds else self.fs
        st = [self.r, self.s, self.fr if self.flags else None, self.fs if self.flags else None]
        return [o[k] for k in OUTS] + st


def pins(**kw):
    s = dict.fromkeys(FIELDS, 0)
    s.update(CER_n=1, CES_n=1, OEBR_n=1, OEAS_n=1)
    s.update(kw)
    return s


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('selftest: %s: got %s, want %s' % (what, got, want))

    for part in ('2950', '2951', '2952', '2953'):
        inv = 0xFF if part in ('2951', '2953') else 0
        c = Am2950(part)
        c.step(pins(CPR=1, CER_n=0, A_in=0x3C))
        o = dict(zip(TRACE, c.step(pins(OEBR_n=0))))
        expect(part + ' A to B', (o['B_out'], o['B_oe'], o['R']), (0x3C ^ inv, 1, 0x3C))
        if c.flags:
            expect(part + ' FR set by the load', o['FR'], 1)
            o = dict(zip(TRACE, c.step(pins(CLRR=1))))
            expect(part + ' FR cleared', o['FRq'], 0)
            o = dict(zip(TRACE, c.step(pins(CPS=1, CES_n=0, CLRS=1, B_in=0x81))))
            expect(part + ' clear wins in one line', (o['S'], o['FSq']), (0x81, 0))
        o = dict(zip(TRACE, c.step(pins(CPS=1, CES_n=0, OEBR_n=0, B_in=0xFF))))
        expect(part + ' S loads the B drive', o['S'], 0x3C ^ inv)
        k = Am2950(part, True)
        if k.flags:
            k.step(pins(CER_n=0, CLRR=1))
            o = dict(zip(TRACE, k.step(pins(CER_n=0, CLRR=1))))
            expect(part + '_CLK held CLR does not clear again', o['FRq'], 1)
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(lines, seed):
    rng = random.Random(seed)
    for _ in range(lines):
        s = dict(CPR=int(rng.random() < 0.5), CPS=int(rng.random() < 0.5),
                 CLRR=int(rng.random() < 0.15), CLRS=int(rng.random() < 0.15),
                 CER_n=int(rng.random() < 0.5), CES_n=int(rng.random() < 0.5),
                 OEBR_n=int(rng.random() < 0.5), OEAS_n=int(rng.random() < 0.5),
                 A_in=rng.getrandbits(8), B_in=rng.getrandbits(8))
        # in the base parts, keep a register from loading a bus driven by the
        # other register while that one changes on its own clock
        if s['CPR'] and s['CPS'] and not s['CER_n'] and not s['CES_n'] and \
                not (s['OEAS_n'] and s['OEBR_n']):
            s['CPS'] = 0
        print(' '.join('%02x' % s[k] if k.endswith('_in') else '%x' % s[k] for k in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, part='2950', clk=''):
    clocked = clk == 'clk'
    name = 'am' + part + ('_clk' if clocked else '')
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip, bad = Am2950(part, clocked), 0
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
