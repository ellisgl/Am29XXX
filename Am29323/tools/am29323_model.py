#!/usr/bin/env python3
"""Reference model of the Am29323 / Am29C323 32-bit parallel multiplier.

Written from the datasheet text and tables (Tables 1-5, the data format
pages and the pin descriptions), separately from the RTL. Numbers are plain
Python integers: the multiplier works on the true values of the operands and
the accumulator keeps 67 bits in two's complement.

Usage:
    am29323_model.py selftest
    am29323_model.py gen <cycles> <seed>     random stimulus on stdout
    am29323_model.py gen64 <products> <seed> Table 5 microcode, random operands
    am29323_model.py check <stim> <trace>
    am29323_model.py check64 <stim> <trace>  also checks each 128-bit product

Stimulus line (hex fields):
    X Y PX PY ENXA_n ENXB_n ENYA_n ENYB_n ENI_n ENP_n ENT_n XSEL YSEL TCX TCY
    ACC0 ACC1 RND FTX FTY FTI FTP FA TSEL PSEL0 PSEL1 OE_n SLAVE
    PEXT PPEXT REXT PFLT PPFLT RFLT
The P, PP and PRERR pins read PEXT/PPEXT/REXT (another driver) while this
chip does not drive them, and its own value XOR PFLT/PPFLT/RFLT (a short)
while it does.

Trace line: P_out P_oe PP_out PP_oe PRERR_out PRERR_oe HDERR | then, after
the clock edge, PR T XA XB YA YB IR.
"""
import random
import sys

FIELDS = ('X Y PX PY ENXA_n ENXB_n ENYA_n ENYB_n ENI_n ENP_n ENT_n XSEL YSEL '
          'TCX TCY ACC0 ACC1 RND FTX FTY FTI FTP FA TSEL PSEL0 PSEL1 OE_n SLAVE '
          'PEXT PPEXT REXT PFLT PPFLT RFLT').split()
OUTS = ['P_out', 'P_oe', 'PP_out', 'PP_oe', 'PRERR_out', 'PRERR_oe', 'HDERR']
STATE = ['PR', 'T', 'XA', 'XB', 'YA', 'YB', 'IR']
KEYS = OUTS + STATE

M32 = (1 << 32) - 1
M64 = (1 << 64) - 1
M67 = (1 << 67) - 1

# Instruction register fields, in the order this model packs them.
IR_FIELDS = ['XSEL', 'YSEL', 'TCX', 'TCY', 'ACC0', 'ACC1', 'RND']


def value(word, tc):
    """True value of a 32-bit operand: two's complement when tc, else unsigned."""
    return word - (1 << 32) if tc and word >> 31 else word


def to67(v):
    return v & M67


def from67(r):
    return r - (1 << 67) if r >> 66 else r


def parity(x, nbytes):
    """Even parity bit per byte: the bit that makes the byte's ones count even."""
    return sum((bin((x >> (8 * k)) & 0xFF).count('1') & 1) << k for k in range(nbytes))


# Table 1. Accumulator operation: what the product is added to.
def feedback(acc1, acc0, pr):
    op = {(0, 0): 'PASS', (0, 1): 'ACCUMULATE', (1, 0): 'INVALID', (1, 1): 'SHIFT'}[(acc1, acc0)]
    if op == 'ACCUMULATE':
        return from67(pr)
    if op == 'SHIFT':
        # "shifts the value in the product register 32 bits to the right ...
        # and sign extends"
        return from67(pr) >> 32
    # PASS; INVALID is read as PASS (see docs/datasheet-notes.md).
    return 0


# "P(i-1)", "P(i)", "P(i+31)", "P(i+32)": output bit i is product bit i+k.
def window(p64, k):
    if k < 0:
        return (p64 << -k) & M32
    return (p64 >> k) & M32


# Table 2 (TSEL, FA) and Table 3 (PSEL1, PSEL0, FA) as offsets k.
T_SEL = {(0, 0): -1, (0, 1): 0, (1, 0): 31, (1, 1): 32}
P_SEL = {(0, 1, 0): -1, (0, 1, 1): 0, (1, 0, 0): 31, (1, 0, 1): 32}


class Am29323:
    def __init__(self):
        self.pr = 0             # 67-bit register contents, unsigned encoding
        self.t = 0
        self.xa = self.xb = self.ya = self.yb = 0
        self.ir = {f: 0 for f in IR_FIELDS}

    def internal(self, s):
        """Combinational values for stimulus s (a dict of FIELDS)."""
        ins = {f: s[f] for f in IR_FIELDS} if s['FTI'] else self.ir
        x = s['X'] if s['FTX'] else (self.xa if ins['XSEL'] else self.xb)
        y = s['Y'] if s['FTY'] else (self.ya if ins['YSEL'] else self.yb)
        prod = value(x, ins['TCX']) * value(y, ins['TCY'])
        total = feedback(ins['ACC1'], ins['ACC0'], self.pr) + prod
        if ins['RND']:
            total += 1 << 31            # a 1 in the MSB of the lower 32 bits
        adder = to67(total)
        src = (adder if s['FTP'] else self.pr) & M64
        psel = (s['PSEL1'], s['PSEL0'])
        if psel == (0, 0):
            pval = self.t
        elif psel == (1, 1):
            pval = self.t               # disabled; value not visible
        else:
            pval = window(src, P_SEL[psel + (s['FA'],)])
        prerr = int(parity(s['X'], 4) != s['PX'] or parity(s['Y'], 4) != s['PY'])
        enabled = psel != (1, 1) and not s['OE_n']
        return dict(adder=adder, pval=pval, pp=parity(pval, 4), prerr=prerr,
                    enabled=enabled, ins=ins)

    def step(self, s):
        c = self.internal(s)
        drive_p = c['enabled'] and not s['SLAVE']
        drive_r = not s['SLAVE']
        p_pin = (c['pval'] ^ s['PFLT']) if drive_p else s['PEXT']
        pp_pin = (c['pp'] ^ s['PPFLT']) if drive_p else s['PPEXT']
        r_pin = (c['prerr'] ^ s['RFLT']) if drive_r else s['REXT']
        hd = (c['enabled'] and (p_pin != c['pval'] or pp_pin != c['pp'])) \
            or r_pin != c['prerr']
        out = dict(P_out=c['pval'], P_oe=int(drive_p), PP_out=c['pp'], PP_oe=int(drive_p),
                   PRERR_out=c['prerr'], PRERR_oe=int(drive_r), HDERR=int(hd))
        # Rising edge of CLK: every register loads from the values before it.
        if not s['ENT_n']:
            self.t = window(self.pr & M64, T_SEL[(s['TSEL'], s['FA'])])
        if not s['ENP_n']:
            self.pr = c['adder']
        if not s['ENXA_n']:
            self.xa = s['X']
        if not s['ENXB_n']:
            self.xb = s['X']
        if not s['ENYA_n']:
            self.ya = s['Y']
        if not s['ENYB_n']:
            self.yb = s['Y']
        if not s['ENI_n']:
            self.ir = {f: s[f] for f in IR_FIELDS}
        out.update(PR=self.pr, T=self.t, XA=self.xa, XB=self.xb, YA=self.ya, YB=self.yb,
                   IR=sum(self.ir[f] << k for k, f in enumerate(IR_FIELDS)))
        return out


def idle():
    """A stimulus with every register disabled and the outputs off."""
    s = {f: 0 for f in FIELDS}
    s.update(ENXA_n=1, ENXB_n=1, ENYA_n=1, ENYB_n=1, ENI_n=1, ENP_n=1, ENT_n=1,
             PSEL0=1, PSEL1=1, OE_n=1, FA=1)
    return s


def with_parity(s):
    s['PX'] = parity(s['X'], 4)
    s['PY'] = parity(s['Y'], 4)
    return s


# ---------------------------------------------------------------- Table 5
# Instruction microcode for a 64 x 64-bit signed multiplication, one column
# per cycle; the pattern repeats every four cycles. TSEL X is written as 0.
# FA is not in the table; the P-port words come out with FA = 1.
TABLE5 = {
    'ENXA_n': [0, 1, 1, 1], 'ENXB_n': [1, 0, 1, 1], 'TCX': [0, 1, 0, 1], 'XSEL': [1, 0, 1, 0],
    'ENYA_n': [0, 1, 1, 1], 'ENYB_n': [1, 0, 1, 1], 'TCY': [0, 0, 1, 1], 'YSEL': [1, 1, 0, 0],
    'ENI_n': [0, 0, 0, 0], 'ENT_n': [1, 0, 0, 1], 'TSEL': [0, 1, 0, 0],
    'ACC0': [0, 1, 1, 1], 'ACC1': [0, 1, 0, 1], 'ENP_n': [0, 0, 0, 0],
    'PSEL0': [1, 1, 0, 0], 'PSEL1': [0, 0, 0, 0],
}
# Table 4: the X and Y buses carry the low word in cycle 0 (mod 4) and the
# high word in cycle 1; the P bus carries P1, P2, P3, P0 in cycles 0-3, the
# P0 of a product in its cycle 3 and P1..P3 in cycles 4..6.


def table5_stim(ops, signed=True):
    """Stimulus for products ops = [(x64, y64), ...], four cycles each, then
    three more to drain the last product."""
    stim = []
    for n in range(4 * len(ops) + 7):
        c = n % 4
        g = n // 4
        s = idle()
        for f, col in TABLE5.items():
            s[f] = col[c]
        if not signed:
            s['TCX'] = s['TCY'] = 0
        s['OE_n'] = 0
        x64, y64 = ops[g] if g < len(ops) else (0, 0)
        if c in (0, 1):
            s['X'] = (x64 >> (32 * c)) & M32
            s['Y'] = (y64 >> (32 * c)) & M32
        stim.append(with_parity(s))
    return stim


def table5_words(trace_p, nops):
    """Collect each product's four P words from the P outputs per cycle:
    product g's P0 is in cycle 4g+3 and P1..P3 in cycles 4g+4..4g+6."""
    out = []
    for g in range(nops):
        b = 4 * g + 3
        out.append(trace_p[b] | trace_p[b + 1] << 32 | trace_p[b + 2] << 64 | trace_p[b + 3] << 96)
    return out


def expect128(x64, y64, signed):
    if signed:
        x64 = x64 - (1 << 64) if x64 >> 63 else x64
        y64 = y64 - (1 << 64) if y64 >> 63 else y64
    return (x64 * y64) & ((1 << 128) - 1)


def run(stim):
    chip = Am29323()
    return [chip.step(s) for s in stim]


# ---------------------------------------------------------------- selftest
def selftest():
    errs = 0

    def expect(name, got, want):
        nonlocal errs
        if got != want:
            errs += 1
            print('selftest %s: got %x want %x' % (name, got, want))

    # Unclocked multiply: every feedthrough on.
    def flow(x, y, tcx, tcy, psel1, psel0, fa, rnd=0):
        s = idle()
        s.update(X=x, Y=y, TCX=tcx, TCY=tcy, FTX=1, FTY=1, FTI=1, FTP=1, RND=rnd,
                 PSEL1=psel1, PSEL0=psel0, FA=fa, OE_n=0)
        return Am29323().step(with_parity(s))

    expect('u*u hi', flow(M32, M32, 0, 0, 1, 0, 1)['P_out'], 0xFFFFFFFE)
    expect('u*u lo', flow(M32, M32, 0, 0, 0, 1, 1)['P_out'], 0x00000001)
    expect('s*s -1*-1 hi', flow(M32, M32, 1, 1, 1, 0, 1)['P_out'], 0)
    expect('s*u -1*max hi', flow(M32, M32, 1, 0, 1, 0, 1)['P_out'], M32)
    expect('s*u -1*max lo', flow(M32, M32, 1, 0, 0, 1, 1)['P_out'], 1)
    # Fractional: 0.5 * 0.5 = 0.25; with FA = 0 the upper word is 0x20000000.
    expect('frac FA0 hi', flow(0x40000000, 0x40000000, 1, 1, 1, 0, 0)['P_out'], 0x20000000)
    expect('frac FA1 hi', flow(0x40000000, 0x40000000, 1, 1, 1, 0, 1)['P_out'], 0x10000000)
    # -1.0 * -1.0 overflows the shifted fractional format (footnote *).
    expect('frac -1*-1', flow(0x80000000, 0x80000000, 1, 1, 1, 0, 0)['P_out'], 0x80000000)
    # Rounding adds 2^31: 0x80000000 * 1 rounds the upper word up.
    expect('rnd', flow(0x80000000, 1, 0, 0, 1, 0, 1, rnd=1)['P_out'], 1)
    expect('no rnd', flow(0x80000000, 1, 0, 0, 1, 0, 1, rnd=0)['P_out'], 0)
    # FA = 0, P(i-1): bit 0 of the lower word is 0 (footnote **).
    expect('FA0 lo', flow(M32, 1, 0, 0, 0, 1, 0)['P_out'], 0xFFFFFFFE)
    # Parity: even, per byte.
    expect('parity', parity(0x01030700, 4), 0b1010)
    s = with_parity(idle())
    s['PX'] ^= 4
    expect('prerr', Am29323().step(s)['PRERR_out'], 1)

    # Table 5: 64 x 64-bit products, signed and unsigned.
    rng = random.Random(5)
    edge = [0, 1, M64, 1 << 63, M64 >> 1, 0xFFFFFFFF, 1 << 32]
    for signed in (True, False):
        ops = [(rng.choice(edge), rng.choice(edge)) for _ in range(8)] + \
              [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(40)]
        outs = run(table5_stim(ops, signed))
        got = table5_words([o['P_out'] for o in outs], len(ops))
        for (x, y), g in zip(ops, got):
            expect('64x64 %s %x*%x' % ('s' if signed else 'u', x, y), g, expect128(x, y, signed))

    # Accumulate: sum of products and the 67-bit overflow room.
    chip = Am29323()
    for k in range(8):
        s = idle()
        s.update(X=M32, Y=M32, FTX=1, FTY=1, FTI=1, ENP_n=0, ACC0=int(k > 0))
        chip.step(with_parity(s))
    expect('acc 8 * max^2', chip.pr, 8 * M32 * M32)

    print('selftest: %d errors' % errs)
    return 1 if errs else 0


# ---------------------------------------------------------------- random
def gen_stim(cycles, seed):
    rng = random.Random(seed)
    special = [0, 1, M32, 0x80000000, 0x7FFFFFFF, 0xFFFF0000, 0x0000FFFF]
    chip = Am29323()
    stim = []
    slave = 0
    for _ in range(cycles):
        if rng.random() < 0.01:
            slave ^= 1
        s = {f: 0 for f in FIELDS}
        for f in ('X', 'Y'):
            s[f] = rng.choice(special) if rng.random() < 0.3 else rng.getrandbits(32)
        for f in ('ENXA_n', 'ENXB_n', 'ENYA_n', 'ENYB_n', 'ENT_n'):
            s[f] = int(rng.random() < 0.5)
        s['ENI_n'] = int(rng.random() < 0.2)
        s['ENP_n'] = int(rng.random() < 0.15)
        for f in ('XSEL', 'YSEL', 'TCX', 'TCY', 'FA', 'TSEL', 'PSEL0', 'PSEL1'):
            s[f] = rng.randrange(2)
        s['ACC1'], s['ACC0'] = rng.choice([(0, 0), (0, 1), (1, 1), (0, 1), (1, 1), (1, 0)])
        s['RND'] = int(rng.random() < 0.3)
        for f in ('FTX', 'FTY', 'FTI', 'FTP'):
            s[f] = int(rng.random() < 0.25)
        s['OE_n'] = int(rng.random() < 0.15)
        s['SLAVE'] = slave
        with_parity(s)
        if rng.random() < 0.08:
            s['PX'] ^= 1 << rng.randrange(4)
        if rng.random() < 0.08:
            s['PY'] ^= 1 << rng.randrange(4)
        # Another driver on the bus: in slave mode usually a correct master.
        c = chip.internal(s)
        if slave and rng.random() < 0.8:
            s['PEXT'], s['PPEXT'], s['REXT'] = c['pval'], c['pp'], c['prerr']
            if rng.random() < 0.2:
                k = rng.randrange(3)
                if k == 0:
                    s['PEXT'] ^= 1 << rng.randrange(32)
                elif k == 1:
                    s['PPEXT'] ^= 1 << rng.randrange(4)
                else:
                    s['REXT'] ^= 1
        else:
            s['PEXT'], s['PPEXT'], s['REXT'] = rng.getrandbits(32), rng.getrandbits(4), rng.randrange(2)
        if rng.random() < 0.05:
            s['PFLT'] = 1 << rng.randrange(32)
        if rng.random() < 0.03:
            s['PPFLT'] = 1 << rng.randrange(4)
        if rng.random() < 0.03:
            s['RFLT'] = 1
        chip.step(s)
        stim.append(s)
    return stim


def emit(stim):
    for s in stim:
        print(' '.join('%x' % s[f] for f in FIELDS))


def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1               # x or z


def read_stim(path):
    with open(path) as fh:
        return [dict(zip(FIELDS, [int(v, 16) for v in ln.split()])) for ln in fh if ln.strip()]


def check(stim_path, trace_path, tag='am29323'):
    stim = read_stim(stim_path)
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1, None
    chip = Am29323()
    bad = 0
    got_p = []
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = chip.step(s)
        got = dict(zip(KEYS, [hexval(x) for x in tl.replace('|', ' ').split()]))
        got_p.append(got['P_out'])
        diff = [k for k in KEYS if want[k] != got.get(k)]
        if diff:
            bad += 1
            if bad <= 10:
                k = diff[0]
                print('%s cycle %d: %s want %x got %s' % (
                    tag, n, k, want[k], 'X' if got.get(k, -1) < 0 else '%x' % got[k]))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return (1 if bad else 0), got_p


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        emit(gen_stim(int(argv[2]), int(argv[3])))
        return 0
    if cmd == 'gen64':
        rng = random.Random(int(argv[3]))
        n = int(argv[2])
        ops = [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(n)]
        signed = [s for s in table5_stim(ops, True)]
        unsigned = table5_stim(ops, False)
        emit(signed + unsigned)
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3])[0]
    if cmd == 'check64':
        rc, got_p = check(argv[2], argv[3], 'am29323 64x64')
        if got_p is None:
            return 1
        # Rebuild the operands from the stimulus and check each product.
        stim = read_stim(argv[2])
        half = len(stim) // 2
        bad = 0
        nprod = 0
        for part, signed in ((0, True), (1, False)):
            st = stim[part * half:(part + 1) * half]
            ps = got_p[part * half:(part + 1) * half]
            nops = (len(st) - 7) // 4
            ops = [(st[4 * g]['X'] | st[4 * g + 1]['X'] << 32,
                    st[4 * g]['Y'] | st[4 * g + 1]['Y'] << 32) for g in range(nops)]
            for (x, y), w in zip(ops, table5_words(ps, nops)):
                nprod += 1
                if w != expect128(x, y, signed):
                    bad += 1
                    if bad <= 5:
                        print('64x64 %s: %x * %x gave %x' % ('signed' if signed else 'unsigned',
                                                             x, y, w))
        print('am29323 64x64: %d products from the P port, %d wrong' % (nprod, bad))
        return 1 if rc or bad else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
