#!/usr/bin/env python3
"""Reference model for the Am29325 32-bit floating-point processor, written
from the AMD 1988 data book (pp. 4-24..4-75). The ALU is modelled with exact
rational arithmetic: the infinitely precise result is formed, rounded to the
destination format, then checked for exceptions, as in the data book's
Figure 1.

  selftest                      data book examples and cross-checks
  gen N SEED / check STIM TRACE pin-level test (two clock edges per line)

Stimulus (hex): I IEEE RND PROJ S16 ONEBUS FT0 FT1 ENR_n ENS_n ENF_n OE_n
                R1 S1 R2 S2
  I is I4..I0. R1/S1 are on the buses for the falling CLK edge, R2/S2 for
  the rising edge.
Trace (hex): sampled with CLK LOW just before the rising edge, then with
             CLK HIGH after it, each as  F F_oe_lo F_oe_hi FLAGS
  FLAGS is {INVALID, OVERFLOW, UNDERFLOW, INEXACT, ZERO, NAN}.
"""
import random
import struct
import sys
from fractions import Fraction as Fr

M32 = 0xFFFFFFFF
QNAN_INV = 0x7FA00000         # IEEE quiet NAN for invalid operations
DEC_RESV = 0x80000000         # DEC-reserved operand for overflow / invalid
RN, RM, RP, RZ = 0, 1, 2, 3   # RND1:RND0 (Table 5)
ADD, SUB, MUL, TWO_MINUS, I2F, F2I, I2D, D2I = range(8)


def flags(inv=0, ovf=0, unf=0, ine=0, zer=0, nan=0):
    return (inv << 5) | (ovf << 4) | (unf << 3) | (ine << 2) | (zer << 1) | nan


def ilog2(a):
    """floor(log2(a)) for a positive Fraction."""
    x = a.numerator.bit_length() - a.denominator.bit_length()
    if a < Fr(2) ** x:
        x -= 1
    elif a >= Fr(2) ** (x + 1):
        x += 1
    return x


def round_mag(scaled, neg, mode, dec):
    """Round a non-negative Fraction to an integer. Returns (n, inexact)."""
    q = scaled.numerator // scaled.denominator
    rem = scaled - q
    if rem == 0:
        return q, False
    if mode == RN:
        up = rem > Fr(1, 2) or (rem == Fr(1, 2) and (dec or q & 1))
    elif mode == RM:
        up = neg
    elif mode == RP:
        up = not neg
    else:
        up = False
    return q + (1 if up else 0), True


def round24(v, mode, dec):
    """Round a nonzero Fraction to 24 significant bits, exponent unbounded."""
    neg = v < 0
    a = -v if neg else v
    x = ilog2(a)
    q, inexact = round_mag(a / Fr(2) ** (x - 23), neg, mode, dec)
    r = Fr(q) * Fr(2) ** (x - 23)
    return (-r if neg else r), inexact


# ---- formats ----------------------------------------------------------------
def ieee_decode(w):
    """('zero', sign) / ('inf', sign) / ('nan', signalling) / ('num', value)."""
    s, e, f = w >> 31, (w >> 23) & 0xFF, w & 0x7FFFFF
    if e == 255:
        return ('inf', s) if f == 0 else ('nan', (f >> 22) & 1)
    if e == 0:                                # denormals are taken as zero
        return ('zero', s)
    v = Fr(0x800000 | f, 1 << 23) * Fr(2) ** (e - 127)
    return ('num', -v if s else v)


def dec_decode(w):
    s, e, f = w >> 31, (w >> 23) & 0xFF, w & 0x7FFFFF
    if e == 0:
        return ('resv', w) if s else ('zero', 0)
    v = Fr(0x800000 | f, 1 << 24) * Fr(2) ** (e - 128)
    return ('num', -v if s else v)


def encode(v, dec):
    """Encode a rounded nonzero value; returns (word, ovf, unf)."""
    neg = v < 0
    a = -v if neg else v
    x = ilog2(a)
    hi, lo, bias = (127, -128, 129) if dec else (128, -126, 127)
    if x >= hi:
        return (DEC_RESV if dec else (0xFF800000 if neg else 0x7F800000)), 1, 0
    if x < lo:
        return (0 if dec or not neg else 0x80000000), 0, 1
    frac = int(a / Fr(2) ** x * (1 << 23)) - (1 << 23)
    return (int(neg) << 31) | ((x + bias) << 23) | frac, 0, 0


def quiet(w):
    return ((w & ~(1 << 22)) | (1 << 21)) & 0x7FFFFFFF


def finish(v, mode, dec):
    """Round and range-check an exact nonzero floating-point result."""
    r, inexact = round24(v, mode, dec)
    w, ovf, unf = encode(r, dec)
    if ovf:
        return w, flags(ovf=1, ine=1, nan=int(dec))
    if unf:
        return w, flags(unf=1, ine=1, zer=1)
    return w, flags(ine=int(inexact))


def zero_word(neg, dec):
    return 0 if dec or not neg else 0x80000000


def alu(op, R, S, ieee, rnd, proj):
    dec = not ieee
    if op == I2D:                             # IEEE-TO-DEC: independent of mode
        k, v = ieee_decode(R)
        if k == 'nan':
            return DEC_RESV, flags(inv=1, nan=1)
        if k == 'inf' or (k == 'num' and abs(v) >= 2 ** 127):
            return DEC_RESV, flags(ovf=1, ine=1, nan=1)
        if k == 'zero':
            return 0, flags(zer=1)
        return encode(v, True)[0], 0
    if op == D2I:
        k, v = dec_decode(R)
        if k == 'resv':
            return QNAN_INV, flags(inv=1, nan=1)
        if k == 'zero':
            return 0, flags(zer=1)
        if abs(v) < Fr(2) ** -126:
            return zero_word(v < 0, False), flags(unf=1, ine=1, zer=1)
        return encode(v, False)[0], 0
    decode = dec_decode if dec else ieee_decode
    if op == I2F:
        n = R - (1 << 32) if R >> 31 else R
        if n == 0:
            return 0, flags(zer=1)
        return finish(Fr(n), rnd, dec)
    if op == F2I:
        k, v = decode(R)
        if k == 'resv':
            return R, flags(nan=1)
        if k == 'nan':
            return quiet(R), flags(inv=1, nan=1)
        if k == 'inf':
            return QNAN_INV, flags(inv=1, nan=1)
        if k == 'zero':
            return 0, flags(zer=1)
        n, inexact = round_mag(abs(v), v < 0, rnd, dec)
        n = -n if v < 0 else n
        if n > 2 ** 31 - 1 or n < -2 ** 31:
            return (DEC_RESV if dec else QNAN_INV), flags(inv=1, nan=1)
        return n & M32, flags(ine=int(inexact), zer=int(n == 0))
    # two-operand floating-point operations
    a = ('num', Fr(2)) if op == TWO_MINUS else decode(R)
    b = decode(S)
    used = [a, b]
    if dec:
        for k, w in ((a, R), (b, S)):
            if k[0] == 'resv' and not (op == TWO_MINUS and k is a):
                return k[1], flags(nan=1)
    else:
        nans = [(k, w) for k, w in ((a, R), (b, S)) if k[0] == 'nan']
        if nans:
            inv = any(k[1] for k, _ in nans)
            return quiet(nans[0][1]), flags(inv=inv, nan=1)
    del used
    if op == MUL:
        if a[0] == 'inf' or b[0] == 'inf':
            if a[0] == 'zero' or b[0] == 'zero':
                return QNAN_INV, flags(inv=1, nan=1)
            sa = a[1] if a[0] == 'inf' else int(a[1] < 0) if a[0] == 'num' else a[1]
            sb = b[1] if b[0] == 'inf' else int(b[1] < 0) if b[0] == 'num' else b[1]
            return (0x7F800000 | ((sa ^ sb) << 31)), 0
        if a[0] == 'zero' or b[0] == 'zero':
            sa = a[1] if a[0] == 'zero' else int(a[1] < 0)
            sb = b[1] if b[0] == 'zero' else int(b[1] < 0)
            return zero_word(sa ^ sb, dec), flags(zer=1)
        return finish(a[1] * b[1], rnd, dec)
    # addition: R + S, R - S, 2 - S
    neg_b = op in (SUB, TWO_MINUS)

    def sgn(k, flip):
        s = k[1] if k[0] in ('inf', 'zero') else int(k[1] < 0)
        return s ^ int(flip)

    sa, sb = sgn(a, False), sgn(b, neg_b)
    if a[0] == 'inf' or b[0] == 'inf':
        if a[0] == 'inf' and b[0] == 'inf':
            if sa != sb or proj:
                return QNAN_INV, flags(inv=1, nan=1)
            return 0x7F800000 | (sa << 31), 0
        s = sa if a[0] == 'inf' else sb
        return 0x7F800000 | (s << 31), 0
    va = a[1] if a[0] == 'num' else Fr(0)
    vb = b[1] if b[0] == 'num' else Fr(0)
    v = va - vb if neg_b else va + vb
    if v == 0:
        if a[0] == 'zero' and b[0] == 'zero' and sa == sb:
            return zero_word(sa, dec), flags(zer=1)
        return zero_word(rnd == RM, dec), flags(zer=1)
    return finish(v, rnd, dec)


# ---- the chip ---------------------------------------------------------------
class Chip:
    def __init__(self):
        self.R = self.S = self.F = 0
        self.FL = 0
        self.tr = self.ts = 0                  # falling-edge holding registers

    def buses(self, c, Rp, Sp):
        if c['S16']:
            return (Rp & 0xFFFF0000) | (self.tr & 0xFFFF), (Sp & 0xFFFF0000) | (self.ts & 0xFFFF)
        if c['ONEBUS']:
            return Rp, self.ts
        return Rp, Sp

    def alu_now(self, c, Rp, Sp):
        r_eff = Rp if c['FT0'] else self.R
        s_eff = Sp if c['FT0'] else self.S
        s_port = self.F if c['I'] & 8 else s_eff
        return alu(c['I'] & 7, r_eff, s_port, c['IEEE'], c['RND'], c['PROJ'])

    def pins(self, c, Rp, Sp, clk):
        f, fl = self.alu_now(c, Rp, Sp)
        fo = f if c['FT1'] else self.F
        flo = fl if c['FT1'] else self.FL
        en = not c['OE_n']
        if c['S16']:
            lo, hi = en and clk, en and not clk
        else:
            lo = hi = en
        return [fo, int(lo), int(hi), flo]

    def line(self, c):
        self.tr, self.ts = c['R1'], c['S1']    # falling edge
        out = self.pins(c, c['R2'], c['S2'], 0)
        f, fl = self.alu_now(c, c['R2'], c['S2'])
        rbus, sbus = self.buses(c, c['R2'], c['S2'])
        nr = f if c['I'] & 16 else rbus
        if not c['ENR_n']:
            self.R = nr
        if not c['ENS_n']:
            self.S = sbus
        if not c['ENF_n']:
            self.F, self.FL = f, fl
        return out + self.pins(c, c['R2'], c['S2'], 1)


FIELDS = 'I IEEE RND PROJ S16 ONEBUS FT0 FT1 ENR_n ENS_n ENF_n OE_n R1 S1 R2 S2'.split()


def operand(rng, ieee):
    r = rng.random()
    if r < 0.06:
        return rng.choice([0, 0x80000000, 0x7F800000, 0xFF800000, 0x3F800000, 0x40000000,
                           0xBF800000, 0x7F7FFFFF, 0x00800000, 0x80800000, 0x7FA00000,
                           0x01000000, 0x41000000, 0x40800000])
    if r < 0.12:                              # NANs, denormals, reserved operands
        return rng.choice([0x7F800000 | rng.getrandbits(23) | 1, 0xFF800000 | rng.getrandbits(23) | 1,
                           rng.getrandbits(23), 0x80000000 | rng.getrandbits(23),
                           0x80000000 | rng.getrandbits(23), rng.getrandbits(23)])
    if r < 0.22:                              # integers (INT-TO-FP)
        return rng.choice([rng.getrandbits(rng.randrange(1, 33)),
                           (-rng.getrandbits(rng.randrange(1, 32))) & M32])
    if r < 0.32:                              # exponent extremes
        e = rng.choice([1, 2, 3, 4, 126, 127, 128, 129, 150, 157, 158, 159, 251, 252, 253, 254, 255])
        return (rng.getrandbits(1) << 31) | (e << 23) | rng.getrandbits(23)
    if r < 0.40:                              # short fractions: exact and halfway results
        e = rng.randrange(100, 160)
        return (rng.getrandbits(1) << 31) | (e << 23) | (rng.getrandbits(6) << 17)
    e = rng.randrange(1, 255) if rng.random() < 0.3 else rng.randrange(110, 145)
    return (rng.getrandbits(1) << 31) | (e << 23) | rng.getrandbits(23)


def near(rng, x):
    """An operand close to x (cancellation, exponent differences near 24)."""
    k = rng.random()
    if k < 0.15:                              # x itself or -x (inf +/- inf, x - x)
        return x ^ (rng.getrandbits(1) << 31)
    if k < 0.4:
        return x ^ (1 << 31) ^ rng.getrandbits(rng.randrange(0, 6))
    if k < 0.7:
        d = rng.randrange(0, 30) << 23
        return (x - d) & M32 if (x >> 23) & 0xFF > d >> 23 else x
    return (x + rng.getrandbits(3)) & M32


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        ieee = int(rng.random() < 0.65)
        r2 = operand(rng, ieee)
        s2 = near(rng, r2) if rng.random() < 0.3 else operand(rng, ieee)
        r1, s1 = operand(rng, ieee), operand(rng, ieee)
        mode = rng.choice([0, 0, 0, 1, 2])     # 32-bit two-bus, one-bus, 16-bit
        c = dict(I=rng.randrange(32), IEEE=ieee, RND=rng.randrange(4), PROJ=rng.getrandbits(1),
                 S16=int(mode == 2), ONEBUS=int(mode == 1), FT0=0, FT1=int(rng.random() < 0.2),
                 ENR_n=int(rng.random() < 0.15), ENS_n=int(rng.random() < 0.15),
                 ENF_n=int(rng.random() < 0.15), OE_n=int(rng.random() < 0.1))
        if mode == 0 and rng.random() < 0.3:
            c['FT0'] = 1
        if c['FT0']:
            c['I'] &= ~16                     # I4 LOW while R and S are transparent
        if c['FT1']:
            c['I'] &= ~8                      # I3 LOW while F is transparent
        if rng.random() < 0.03:               # directed: special pairs straight into the ALU
            specials = [0, 0x80000000, 0x7F800000, 0xFF800000, 0x7F800001, 0x7FC00000,
                        0x00000001, 0x80000000 | rng.getrandbits(23), 0x40000000, r2]
            r2 = rng.choice(specials)
            s2 = rng.choice(specials + [r2, r2 ^ (1 << 31)])
            mode = 0
            c.update(S16=0, ONEBUS=0, FT0=1, FT1=1, I=rng.randrange(8))
        if mode == 1:                         # R and S wired to one input bus
            r1, r2 = s1, s2
        if mode == 2:                         # both halves wired to the 16-bit bus
            r1 = (r1 & 0xFFFF) * 0x10001
            s1 = (s1 & 0xFFFF) * 0x10001
            r2 = (r2 >> 16) * 0x10001
            s2 = (s2 >> 16) * 0x10001
        c.update(R1=r1, S1=s1, R2=r2, S2=s2)
        print(' '.join('%x' % c[k] for k in FIELDS))


def read_lines(path):
    with open(path) as f:
        return [l.split() for l in f if l.strip() and not l.startswith('#')]


def check(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    chip = Chip()
    bad = 0
    names = ['F_low', 'oe_lo_low', 'oe_hi_low', 'FLAGS_low', 'F_high', 'oe_lo_high', 'oe_hi_high',
             'FLAGS_high']
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        c = {k: int(v, 16) for k, v in zip(FIELDS, sl)}
        want = chip.line(c)
        got = [None if 'x' in v or 'z' in v else int(v, 16) for v in tl]
        diff = [(a, b, g) for a, b, g in zip(names, want, got) if b != g]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29325 line %d (I=%02x %s rnd %d): %s' % (
                    n, c['I'], 'IEEE' if c['IEEE'] else 'DEC', c['RND'], ', '.join(
                        '%s want %x got %s' % (a, b, 'x' if g is None else '%x' % g) for a, b, g in diff)))
    if len(S) != len(T):
        print('am29325: %d stimulus lines, %d trace lines' % (len(S), len(T)))
        bad += 1
    print('am29325: %d cycles, %d mismatches' % (len(T), bad))
    return 1 if bad else 0


# ---- selftest ---------------------------------------------------------------
def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def selftest():
    errors = 0

    def expect(what, got, want):
        nonlocal errors
        if got != want:
            errors += 1
            print('selftest %s: got %s want %s' % (what, got, want))

    IE, DE = 1, 0
    # Operations with NANs, examples 1-3
    expect('sNAN add', alu(ADD, 0x3F800000, 0x7FC12345, IE, RN, 0), (0x7FA12345, flags(inv=1, nan=1)))
    expect('two NANs mul', alu(MUL, 0xFFF11111, 0x7FC22222, IE, RN, 0), (0x7FB11111, flags(inv=1, nan=1)))
    expect('qNAN sub', alu(SUB, 0xFF800001, 0x7F800000, IE, RN, 0), (0x7FA00001, flags(nan=1)))
    # DEC-reserved operands, examples 1-2
    expect('DEC resv add', alu(ADD, 0x40800000, 0x80012345, DE, RN, 0), (0x80012345, flags(nan=1)))
    expect('DEC resv mul', alu(MUL, 0x80765432, 0x80000001, DE, RN, 0), (0x80765432, flags(nan=1)))
    # format examples: +3.5 and -11.375
    expect('IEEE-TO-DEC 3.5', alu(I2D, 0x40600000, 0, IE, RN, 0)[0], 0x41600000)
    expect('IEEE-TO-DEC -11.375', alu(I2D, 0xC1360000, 0, DE, RN, 0)[0], 0xC2360000)
    expect('DEC-TO-IEEE 3.5', alu(D2I, 0x41600000, 0, DE, RN, 0)[0], 0x40600000)
    # infinities (Table 4), affine and projective
    expect('inf+inf affine', alu(ADD, 0x7F800000, 0x7F800000, IE, RN, 0), (0x7F800000, 0))
    expect('inf+inf projective', alu(ADD, 0x7F800000, 0x7F800000, IE, RN, 1), (QNAN_INV, flags(inv=1, nan=1)))
    expect('inf-inf', alu(SUB, 0xFF800000, 0xFF800000, IE, RN, 0), (QNAN_INV, flags(inv=1, nan=1)))
    expect('0*inf', alu(MUL, 0x80000000, 0x7F800000, IE, RN, 0), (QNAN_INV, flags(inv=1, nan=1)))
    expect('inf+2', alu(ADD, 0x7F800000, 0x40000000, IE, RN, 0), (0x7F800000, 0))
    # signs of zero
    for rnd, want in ((RN, 0), (RM, 0x80000000), (RP, 0), (RZ, 0)):
        expect('x+(-x) rnd %d' % rnd, alu(ADD, 0x3F800000, 0xBF800000, IE, rnd, 0)[0], want)
        expect('2-2 rnd %d' % rnd, alu(TWO_MINUS, 0, 0x40000000, IE, rnd, 0)[0], want)
    expect('+0-(-0)', alu(SUB, 0, 0x80000000, IE, RM, 0)[0], 0)
    expect('-0-(+0)', alu(SUB, 0x80000000, 0, IE, RN, 0)[0], 0x80000000)
    expect('-0*+x', alu(MUL, 0x80000000, 0x3F800000, IE, RN, 0)[0], 0x80000000)
    # denormal input is a zero of the same sign
    expect('denormal*1', alu(MUL, 0x80000001, 0x3F800000, IE, RN, 0), (0x80000000, flags(zer=1)))
    # overflow is always infinity, underflow is zero
    for rnd in range(4):
        expect('overflow rnd %d' % rnd, alu(MUL, 0x7F000000, 0x40000000, IE, rnd, 0),
               (0x7F800000, flags(ovf=1, ine=1)))
    expect('underflow', alu(MUL, 0x00800000, 0x3F000000, IE, RN, 0), (0, flags(unf=1, ine=1, zer=1)))
    expect('DEC overflow', alu(MUL, 0x7F800000, 0x41000000, DE, RN, 0),
           (DEC_RESV, flags(ovf=1, ine=1, nan=1)))
    # rounding (Figures 9-16): halfway cases, IEEE to even, DEC away from 0
    expect('IEEE halfway', alu(I2F, 0x01000001, 0, IE, RN, 0), (0x4B800000, flags(ine=1)))
    expect('IEEE halfway odd', alu(I2F, 0x01000003, 0, IE, RN, 0), (0x4B800002, flags(ine=1)))
    expect('DEC halfway', alu(I2F, 0x01000001, 0, DE, RN, 0), (0x4C800001, flags(ine=1)))
    expect('int 2^10-2^-2 RN', alu(F2I, f32(1023.75), 0, IE, RN, 0)[0], 1024)
    expect('int -(2^10+2^0+2^-1) RN', alu(F2I, f32(-1025.5), 0, IE, RN, 0)[0], (-1026) & M32)
    expect('int -(2^10+2^0+2^-1) RM', alu(F2I, f32(-1025.5), 0, IE, RM, 0)[0], (-1026) & M32)
    expect('int -(2^10+2^0+2^-1) RP', alu(F2I, f32(-1025.5), 0, IE, RP, 0)[0], (-1025) & M32)
    expect('int 2^10+2^0+2^-3 RP', alu(F2I, f32(1025.125), 0, IE, RP, 0)[0], 1026)
    expect('int 2^10+2^0+2^-3 RZ', alu(F2I, f32(1025.125), 0, IE, RZ, 0)[0], 1025)
    expect('DEC int -1025.5 RN', alu(F2I, alu(I2D, f32(-1025.5), 0, IE, RN, 0)[0], 0, DE, RN, 0)[0],
           (-1026) & M32)
    expect('FP-TO-INT overflow', alu(F2I, f32(2.0 ** 31), 0, IE, RN, 0), (QNAN_INV, flags(inv=1, nan=1)))
    expect('FP-TO-INT -2^31', alu(F2I, f32(-2.0 ** 31), 0, IE, RN, 0), (0x80000000, 0))
    # IEEE multiply against the host's float32 rounding (exact products)
    rng = random.Random(3)
    for _ in range(3000):
        a = (rng.getrandbits(1) << 31) | (rng.randrange(70, 185) << 23) | rng.getrandbits(23)
        b = (rng.getrandbits(1) << 31) | (rng.randrange(70, 185) << 23) | rng.getrandbits(23)
        fa, fb = struct.unpack('<f', struct.pack('<I', a))[0], struct.unpack('<f', struct.pack('<I', b))[0]
        expect('mul %08x*%08x' % (a, b), alu(MUL, a, b, IE, RN, 0)[0], f32(fa * fb))
        if abs((a >> 23 & 255) - (b >> 23 & 255)) < 20:    # sum exact in a double
            expect('add %08x+%08x' % (a, b), alu(ADD, a, b, IE, RN, 0)[0], f32(fa + fb))
    # IEEE <-> DEC round trip
    for _ in range(2000):
        a = (rng.getrandbits(1) << 31) | (rng.randrange(1, 253) << 23) | rng.getrandbits(23)
        d = alu(I2D, a, 0, IE, RN, 0)[0]
        back = alu(D2I, d, 0, IE, RN, 0)[0]
        expect('round trip %08x' % a, back, a)
    print('selftest: %d errors' % errors)
    return 1 if errors else 0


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
