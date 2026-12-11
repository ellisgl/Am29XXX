#!/usr/bin/env python3
"""Reference model of the Am2904 status and shift control unit.

Written from Tables 1-7 of the datasheet (docs/Am2904_1985-databook.pdf),
separately from the RTL. The tables are transcribed as data: Table 6 as one
row of strings per instruction code, Table 4 as expressions per column.

Usage:
    am2904_model.py selftest
    am2904_model.py gen <cycles> <seed>
    am2904_model.py check <stim> <trace>
Stimulus (hex): see FIELDS
Trace (hex):    see TRACE (outputs before the clock edge; U M after it)
"""
import random
import sys

FIELDS = ('I CEu_n CEM_n EZ_n EC_n EN_n EOVR_n IZ IC IN IOVR CX OEY_n OECT_n SE_n '
          'Y_in SIO0_in SIOn_in QIO0_in QIOn_in').split()
OUTS = ('Y_out Y_oe CT CT_OE C0 SIO0_out SIO0_oe SIOn_out SIOn_oe QIO0_out QIO0_oe '
        'QIOn_out QIOn_oe').split()
TRACE = OUTS + ['U', 'M']
# output -> its enable: the output is only compared while enabled
GATED = {'Y_out': 'Y_oe', 'SIO0_out': 'SIO0_oe', 'SIOn_out': 'SIOn_oe',
         'QIO0_out': 'QIO0_oe', 'QIOn_out': 'QIOn_oe'}

# Table 6. Per code I10..I6: (SIO0, SIOn, QIO0, QIOn, loaded into MC); 'Z' =
# not driven, '' = MC not loaded. Names are pins or MSR / input status bits.
TABLE6 = {
    0b00000: ('Z', '0', 'Z', '0', ''),
    0b00001: ('Z', '1', 'Z', '1', ''),
    0b00010: ('Z', '0', 'Z', 'MN', 'SIO0'),
    0b00011: ('Z', '1', 'Z', 'SIO0', ''),
    0b00100: ('Z', 'MC', 'Z', 'SIO0', ''),
    0b00101: ('Z', 'MN', 'Z', 'SIO0', ''),
    0b00110: ('Z', '0', 'Z', 'SIO0', ''),
    0b00111: ('Z', '0', 'Z', 'SIO0', 'QIO0'),
    0b01000: ('Z', 'SIO0', 'Z', 'QIO0', 'SIO0'),
    0b01001: ('Z', 'MC', 'Z', 'QIO0', 'SIO0'),
    0b01010: ('Z', 'SIO0', 'Z', 'QIO0', ''),
    0b01011: ('Z', 'IC', 'Z', 'SIO0', ''),
    0b01100: ('Z', 'MC', 'Z', 'SIO0', 'QIO0'),
    0b01101: ('Z', 'QIO0', 'Z', 'SIO0', 'QIO0'),
    0b01110: ('Z', 'IN^IOVR', 'Z', 'SIO0', ''),
    0b01111: ('Z', 'QIO0', 'Z', 'SIO0', ''),
    0b10000: ('0', 'Z', '0', 'Z', 'SIOn'),
    0b10001: ('1', 'Z', '1', 'Z', 'SIOn'),
    0b10010: ('0', 'Z', '0', 'Z', ''),
    0b10011: ('1', 'Z', '1', 'Z', ''),
    0b10100: ('QIOn', 'Z', '0', 'Z', 'SIOn'),
    0b10101: ('QIOn', 'Z', '1', 'Z', 'SIOn'),
    0b10110: ('QIOn', 'Z', '0', 'Z', ''),
    0b10111: ('QIOn', 'Z', '1', 'Z', ''),
    0b11000: ('SIOn', 'Z', 'QIOn', 'Z', 'SIOn'),
    0b11001: ('MC', 'Z', 'QIOn', 'Z', 'SIOn'),
    0b11010: ('SIOn', 'Z', 'QIOn', 'Z', ''),
    0b11011: ('MC', 'Z', '0', 'Z', ''),
    0b11100: ('QIOn', 'Z', 'MC', 'Z', 'SIOn'),
    0b11101: ('QIOn', 'Z', 'SIOn', 'Z', 'SIOn'),
    0b11110: ('QIOn', 'Z', 'MC', 'Z', ''),
    0b11111: ('QIOn', 'Z', 'SIOn', 'Z', ''),
}

# Table 4, per I3-0, as Python expressions over the column's register:
# z c n v are the selected register's bits; IN, MN the sign inputs.
TABLE4 = {
    0x0: '(n ^ v) | z', 0x1: '(1 - (n ^ v)) & (1 - z)',
    0x2: 'n ^ v', 0x3: '1 - (n ^ v)',
    0x4: 'z', 0x5: '1 - z',
    0x6: 'v', 0x7: '1 - v',
    0x8: 'c | z', 0x9: '(1 - c) & (1 - z)',
    0xA: 'c', 0xB: '1 - c',
    0xC: '(1 - c) | z', 0xD: 'c & (1 - z)',
    0xE: 'n', 0xF: '1 - n',
}
# Exceptions to the general column: I5=I4=0 codes E, F test IN against MN;
# the direct-input column's codes 8, 9 are as printed (note 2: "correct code
# as stated"), the same as codes C, D.
TABLE4_X = {
    (0, 0xE): 'IN ^ MN', (0, 0xF): '1 - (IN ^ MN)',
    (3, 0x8): '(1 - c) | z', (3, 0x9): 'c & (1 - z)',
}


def bits(x):
    """4-bit status word -> dict z c n v (Y bit order: Z C N OVR)."""
    return dict(z=x & 1, c=x >> 1 & 1, n=x >> 2 & 1, v=x >> 3 & 1)


def word(z, c, n, v):
    return z | c << 1 | n << 2 | v << 3


class Am2904:
    def __init__(self):
        self.u = 0      # micro status register
        self.m = 0      # machine status register

    def outputs(self, s):
        """Combinational outputs for the present state and inputs s."""
        i = s['I']
        lo, i54 = i & 0o77, i >> 4 & 3
        st = word(s['IZ'], s['IC'], s['IN'], s['IOVR'])
        o = {}
        # Table 3: Y output
        o['Y_oe'] = int(not s['OEY_n'] and lo != 0)
        o['Y_out'] = (self.u if i54 < 2 else self.m if i54 == 2 else st) if o['Y_oe'] else None
        # Table 4: CT
        reg = self.u if i54 < 2 else self.m if i54 == 2 else st
        expr = TABLE4_X.get((i54, i & 15), TABLE4[i & 15])
        env = dict(bits(reg), IN=s['IN'], MN=bits(self.m)['n'])
        o['CT'] = eval(expr, {}, env) & 1
        o['CT_OE'] = 1 - s['OECT_n']
        # Table 7: C0
        sel = i >> 11 & 3
        if sel < 2:
            o['C0'] = sel
        elif sel == 2:
            o['C0'] = s['CX']
        else:
            c = bits(self.m if i >> 5 & 1 else self.u)['c']
            inv = (i >> 3 & 1) and not (i >> 2 & 1) and not (i >> 1 & 1)
            o['C0'] = c ^ int(inv)
        # Table 6: shift linkage
        row = TABLE6[i >> 6 & 31]
        val = self.shift_values(s)
        for k, pin in enumerate(('SIO0', 'SIOn', 'QIO0', 'QIOn')):
            drive = row[k] != 'Z' and not s['SE_n']
            o[pin + '_oe'] = int(drive)
            o[pin + '_out'] = val[row[k]] if drive else None
        return o

    def shift_values(self, s):
        m = bits(self.m)
        return {'0': 0, '1': 1, 'MC': m['c'], 'MN': m['n'], 'IC': s['IC'],
                'IN^IOVR': s['IN'] ^ s['IOVR'], 'SIO0': s['SIO0_in'], 'SIOn': s['SIOn_in'],
                'QIO0': s['QIO0_in'], 'QIOn': s['QIOn_in']}

    def clock(self, s):
        """The rising CP edge."""
        lo = s['I'] & 0o77
        st = bits(word(s['IZ'], s['IC'], s['IN'], s['IOVR']))
        u, m = bits(self.u), bits(self.m)
        # Table 1: uSR
        nu = self.u
        if not s['CEu_n']:
            if lo in (0o00, 0o02):
                nu = self.m
            elif lo == 0o01:
                nu = 15
            elif lo == 0o03:
                nu = 0
            elif 0o10 <= lo <= 0o17:
                b = ('z', 'c', 'n', 'v')[(lo >> 1) & 3]
                nu = word(**dict(u, **{b: lo & 1}))
            elif lo in (0o06, 0o07):
                nu = word(st['z'], st['c'], st['n'], st['v'] | u['v'])
            elif lo in (0o30, 0o31, 0o50, 0o51, 0o70, 0o71):
                nu = word(st['z'], 1 - st['c'], st['n'], st['v'])
            else:
                nu = word(**st)
        # Table 2: MSR, bit by bit under the enables
        if lo == 0o00:
            d = bits(s['Y_in'])
        elif lo == 0o01:
            d = bits(15)
        elif lo == 0o02:
            d = u
        elif lo == 0o03:
            d = bits(0)
        elif lo == 0o05:
            d = bits(15 - self.m)
        elif lo == 0o04:
            d = dict(z=st['z'], c=m['v'], n=st['n'], v=m['c'])
        elif lo in (0o10, 0o11, 0o30, 0o31, 0o50, 0o51, 0o70, 0o71):
            d = dict(st, c=1 - st['c'])
        else:
            d = st
        nm = dict(m)
        if not s['CEM_n']:
            for b, e in (('z', 'EZ_n'), ('c', 'EC_n'), ('n', 'EN_n'), ('v', 'EOVR_n')):
                if not s[e]:
                    nm[b] = d[b]
        # Table 6 note 3: a shift's MC load overrides the MSR controls
        src = TABLE6[s['I'] >> 6 & 31][4]
        if src and not s['SE_n']:
            nm['c'] = self.shift_values(s)[src]
        self.u, self.m = nu, word(**nm)

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.u, self.m]


def selftest():
    """Table 5: CT codes after A - B on a 4-bit ALU, for every A, B."""
    bad = 0
    for a in range(16):
        for b in range(16):
            r = (a - b) & 15
            c = int(a >= b)                           # carry = no borrow
            n = r >> 3
            sa, sb = a - 16 * (a >> 3), b - 16 * (b >> 3)
            v = int(not (-8 <= sa - sb <= 7))
            z = int(r == 0)
            chip = Am2904()
            for i54, reg in ((3, None), (2, 'm'), (0, 'u')):
                if reg:
                    setattr(chip, reg, word(z, c, n, v))
                base = dict.fromkeys(FIELDS, 0)
                base.update(IZ=z, IC=c, IN=n, IOVR=v, OEY_n=1, SE_n=1)
                want = {  # Table 5: code with CT = H
                    4: a == b, 5: a != b, 0xA: a >= b, 0xB: a < b, 0xD: a > b, 0xC: a <= b,
                    3: sa >= sb, 2: sa < sb, 1: sa > sb, 0: sa <= sb}
                for code, w in want.items():
                    ct = chip.outputs(dict(base, I=i54 << 4 | code))['CT']
                    if ct != int(w):
                        bad += 1
                        if bad < 10:
                            print('table 5: a=%d b=%d col %d code %x: CT %d' % (a, b, i54, code, ct))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        s = {f: rng.randrange(2) for f in FIELDS}
        i = rng.getrandbits(13)
        r = rng.random()
        if r < 0.15:                                   # register / bit operations
            i = i & ~0o77 | rng.choice([0, 1, 2, 3, 4, 5, 6, 7]) | rng.choice([0, 0o10])
        elif r < 0.25:                                 # carry-invert codes
            i = i & ~0o77 | rng.choice([0o10, 0o11, 0o30, 0o31, 0o50, 0o51, 0o70, 0o71])
        s['I'] = i
        s['CEu_n'] = int(rng.random() < 0.3)
        s['CEM_n'] = int(rng.random() < 0.3)
        for e in ('EZ_n', 'EC_n', 'EN_n', 'EOVR_n'):
            s[e] = int(rng.random() < 0.25)
        s['SE_n'] = int(rng.random() < 0.4)
        s['Y_in'] = rng.getrandbits(4)
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2904: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip = Am2904()
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2904 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2904: %d cycles, %d mismatches' % (len(stim), bad))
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
