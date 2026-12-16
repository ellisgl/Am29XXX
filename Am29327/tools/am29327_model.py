#!/usr/bin/env python3
"""Reference model for the Am29C327 double-precision floating-point processor,
written from the AMD 1988 data book (Am29C327, pp. 4-133..4-181, Advance
Information). The ALU uses exact rational arithmetic: each result is formed
exactly, rounded once to the destination format and precision, and checked
for exceptions. Readings of points the data book leaves open are listed in
docs/datasheet-notes.md and docs/open-issues.md.

  selftest                      format and arithmetic checks
  gen N SEED / check STIM TRACE pin-level test (two clock edges per line)

Stimulus (hex), one line per CLK cycle:
  ENI PSEL QSEL TSEL RM I SDF ENR ENS ENF ENRF RFSEL FSEL OEF OES SLAVE_n
  SDR SDS FORCE F_x FL_x R1 S1 R2 S2
  R1/S1 are on the buses for the falling CLK edge, R2/S2 for the rising
  edge. FORCE bit 0 puts F_x on the F pins, bit 1 FL_x on the flag pins.
Trace (hex): with CLK LOW before the rising edge: F F_oe FL FL_oe MSERR;
             then after it: the same five.
  FL is {SIGN, FLAG6 .. FLAG1}.
"""
import random
import struct
import sys
from fractions import Fraction as Fr

M32, M64 = (1 << 32) - 1, (1 << 64) - 1
IEEE, DEC_D, DEC_G, IBM = range(4)
RN, RMI, RPI, RZ, RND, RAZ = range(6)          # RM2..RM0 (Appendix B)
BIG = Fr(10) ** 1000                           # stands for infinity in comparisons


# ---- formats --------------------------------------------------------------------
def fmt_info(fmt, dbl):
    """(exponent bits, fraction bits, bias)."""
    if fmt == IEEE:
        return (11, 52, 1023) if dbl else (8, 23, 127)
    if fmt == DEC_D:
        return (8, 55, 128) if dbl else (8, 23, 128)
    if fmt == DEC_G:
        return (11, 52, 1024) if dbl else (8, 23, 128)
    return (7, 56, 64) if dbl else (7, 24, 64)


def limits(fmt, dbl):
    """Binary formats as 1.f x 2^x: (precision, smallest normal x, largest x)."""
    eb, fb, bias = fmt_info(fmt, dbl)
    if fmt == IEEE:
        return fb + 1, 1 - bias, (1 << eb) - 2 - bias
    return fb + 1, -bias, (1 << eb) - 2 - bias       # DEC: x = e - bias - 1


def ilog2(a):
    x = a.numerator.bit_length() - a.denominator.bit_length()
    if a < Fr(2) ** x:
        x -= 1
    elif a >= Fr(2) ** (x + 1):
        x += 1
    return x


def round_int(a, neg, rm):
    """Round a non-negative Fraction to an integer: (n, inexact)."""
    q = a.numerator // a.denominator
    rem = a - q
    if rem == 0:
        return q, False
    up = {RN: rem > Fr(1, 2) or (rem == Fr(1, 2) and q & 1), RND: rem >= Fr(1, 2),
          RMI: neg, RPI: not neg, RAZ: True, RZ: False}[rm]
    return q + int(up), True


def round_q(a, neg, q, rm):
    n, inex = round_int(a / Fr(2) ** q, neg, rm)
    return Fr(n) * Fr(2) ** q, inex


def unpack(w, fmt, dbl):
    """('num', v) ('zero', s) ('inf', s) ('nan', s, frac, signalling) ('resv',)."""
    eb, fb, bias = fmt_info(fmt, dbl)
    n = 64 if dbl else 32
    s = (w >> (n - 1)) & 1
    e = (w >> fb) & ((1 << eb) - 1)
    f = w & ((1 << fb) - 1)
    if fmt == IEEE:
        if e == (1 << eb) - 1:
            return ('inf', s) if f == 0 else ('nan', s, f, 1 - ((f >> (fb - 1)) & 1))
        if e == 0:
            if f == 0:
                return ('zero', s)
            v = Fr(f, 1 << fb) * Fr(2) ** (1 - bias)
        else:
            v = Fr((1 << fb) | f, 1 << fb) * Fr(2) ** (e - bias)
    elif fmt in (DEC_D, DEC_G):
        if e == 0:
            return ('resv',) if s else ('zero', 0)
        v = Fr((1 << fb) | f, 1 << (fb + 1)) * Fr(2) ** (e - bias)
    else:
        if f == 0:
            return ('zero', s)
        v = Fr(f, 1 << fb) * Fr(16) ** (e - bias)
    return ('num', -v if s else v)


def exp_field(w, fmt, dbl):
    eb, fb, _ = fmt_info(fmt, dbl)
    return (w >> fb) & ((1 << eb) - 1)


def inf_word(s, dbl):
    return (s << 63) | (0x7FF << 52) if dbl else (s << 31) | (0xFF << 23)


def nan_word(s, frac, fdbl, dbl):
    """An IEEE NAN converted to the output precision and made quiet."""
    if fdbl and not dbl:
        frac >>= 29
    elif dbl and not fdbl:
        frac <<= 29
    return inf_word(s, dbl) | frac | ((1 << 51) if dbl else (1 << 22))


def default_nan(dbl):
    return 0x7FF8000000000000 if dbl else 0x7FC00000


def largest(fmt, dbl, s):
    eb, fb, _ = fmt_info(fmt, dbl)
    top = (1 << eb) - (2 if fmt == IEEE else 1)
    return ((s << 63) if dbl else (s << 31)) | (top << fb) | ((1 << fb) - 1)


class Flags:
    def __init__(self):
        self.x = self.u = self.v = self.r = self.i = 0


def pack(v, zsign, fmt, dbl, rm, mode, fl, ibm_zero_e=None):
    """Round the exact finite value v into (fmt, dbl). zsign is the sign of a
    zero result. Sets X, U, V and R in fl."""
    eb, fb, bias = fmt_info(fmt, dbl)
    n = 64 if dbl else 32
    if v == 0:
        if fmt == IEEE:
            return zsign << (n - 1)
        if fmt == IBM and ibm_zero_e is not None and mode['M8']:
            return ibm_zero_e << fb
        return 0
    neg = int(v < 0)
    a = abs(v)
    x = ilog2(a)
    if fmt == IBM:
        k = x // 4 + 1                            # value = 0.f x 16^k
        r, inex = round_q(a, neg, 4 * k - fb, rm)
        if r >= Fr(16) ** k:
            k += 1
        fl.x |= inex
        be = k + bias
        if be > (1 << eb) - 1:
            fl.v = 1
            if mode['M4']:
                fl.x = 1
                return largest(fmt, dbl, neg)
            be &= (1 << eb) - 1
        elif be < 0:
            fl.u = 1
            if not mode['M9']:
                fl.x = 1
                return 0
            be &= (1 << eb) - 1
        return (neg << (n - 1)) | (be << fb) | int(r / Fr(16) ** k * (1 << fb))
    p, emin, emax = limits(fmt, dbl)
    r, inex = round_q(a, neg, x - (p - 1), rm)    # unbounded exponent
    xr = ilog2(r)
    wrapb = 1536 if dbl else 192
    ieee = fmt == IEEE
    trap = ieee and mode['M6']

    def enc(r, xe):
        frac = int(r * Fr(2) ** (p - 1 - xe)) - (1 << (p - 1))
        efield = (xe + bias + (0 if ieee else 1)) & ((1 << eb) - 1)   # wraps (traps)
        return (neg << (n - 1)) | (efield << fb) | frac

    if xr > emax:
        fl.v = 1
        if trap:
            fl.x |= inex
            return enc(r / Fr(2) ** wrapb, xr - wrapb)
        fl.x = 1
        if (mode['M4'] and not trap) or (ieee and (rm == RZ or (rm == RMI and not neg)
                                                  or (rm == RPI and neg))):
            return largest(fmt, dbl, neg)
        if ieee:
            return inf_word(neg, dbl)
        fl.r = 1
        return 1 << (n - 1)
    if xr < emin:
        if not ieee:
            fl.u = fl.x = 1
            return 0
        if trap:
            fl.u = 1
            fl.x |= inex
            return enc(r * Fr(2) ** wrapb, xr + wrapb)
        if mode['M7']:
            fl.u = fl.x = 1
            return neg << (n - 1)
        rd, inex = round_q(a, neg, emin - (p - 1), rm)
        fl.x |= inex
        fl.u |= inex
        if rd == 0:
            return neg << (n - 1)
        if ilog2(rd) >= emin:
            return enc(rd, emin)
        return (neg << (n - 1)) | int(rd * Fr(2) ** (p - 1 - emin))
    fl.x |= inex
    return enc(r, xr)


# ---- flag organization (Table 6): columns SIGN, F6 .. F1 -----------------------
def table6(cls, op):
    """Which of X, U, V, R, I (columns 5, 4, 3, 2, 1) the row reports."""
    T = {
        IEEE: {0: 'XUVRI', 1: 'XUVRI', 2: 'XUVRI', 6: 'X.VRI', 7: 'X.VRI', 8: '.UVRI',
               9: 'X.VRI', 10: '.UVRI', 11: 'XUVRI', 12: 'XUVRI'},
        DEC_D: {0: 'X.VR.', 1: 'XUVR.', 2: 'XUVR.', 6: 'X.VRI', 7: 'X.VRI', 8: '.UVR.',
                9: 'X.VR.', 10: '.UVRI', 11: 'XUVRI', 12: 'XUVRI'},
        DEC_G: {0: 'XUVR.', 1: 'XUVR.', 2: 'XUVR.', 6: 'X.VRI', 7: 'X.VRI', 8: '.UVR.',
                9: 'X.VR.', 10: '.UVRI', 11: 'XUVRI', 12: 'XUVRI'},
        IBM: {0: 'X.V..', 1: 'XUV..', 2: 'XUV..', 6: 'X.V..', 7: 'X.V..', 8: '.UV..',
              9: 'X.V..', 10: '..V.I', 11: 'XUVR.', 12: 'XUVRI'},
    }
    return T[cls][op]


def fp_flags(op, fmt, S, Z, fl, cmp, W):
    b = [0] * 7                                   # b[6] SIGN, b[5] FLAG6 .. b[0] FLAG1
    b[6] = S
    if op == 3:
        b[5], b[4], b[3] = cmp[0], cmp[1], cmp[2]
        if fmt != IBM:
            b[2], b[1] = cmp[3], fl.r
        if fmt == IEEE:
            b[0] = fl.i
    elif op in (4, 5):
        b[5], b[3] = Z, W
        if fmt != IBM:
            b[1] = fl.r
        if fmt == IEEE:
            b[0] = fl.i
    else:
        row = table6(fmt, op)
        b[5] = Z
        for col, ch, val in zip((4, 3, 2, 1, 0), row, (fl.x, fl.u, fl.v, fl.r, fl.i)):
            if ch != '.':
                b[col] = val
    return sum(v << i for i, v in enumerate(b))


# ---- the ALU ------------------------------------------------------------------
def wrap(v, n):
    return v & ((1 << n) - 1)


def sx(w, n):
    return w - (1 << n) if w >> (n - 1) else w


def fits(v, n):
    return -(1 << (n - 1)) <= v < (1 << (n - 1))


def opw(o):
    """The operand word at its own precision (SP is the most-significant word)."""
    w, d = o
    return w if d else w >> 32


def out_word(w, dbl):
    return w & M64 if dbl else ((w & M32) << 32) | (w & M32)


def chg(k, code):
    """Input sign-change block: 0 keep, 1 invert, 2 set 0, 3 set 1."""
    if code == 0 or k[0] == 'resv':
        return k
    s = int(k[1] < 0) if k[0] == 'num' else k[1]
    ns = [s, 1 - s, 0, 1][code]
    if k[0] == 'num':
        return ('num', -abs(k[1]) if ns else abs(k[1]))
    return (k[0], ns) + k[2:]


def sgn(k):
    return int(k[1] < 0) if k[0] == 'num' else (1 if k[0] == 'resv' else k[1])


def val(k):
    """Value for comparisons (infinities as +/-BIG)."""
    if k[0] == 'num':
        return k[1]
    if k[0] == 'inf':
        return -BIG if k[1] else BIG
    return Fr(0)


def ichg(v, code):
    return [v, -v, abs(v), -abs(v)][code]


def alu(ins, ops, mode):
    """ins: I (14 bits), RM, SDF. ops: 'P','Q','T' -> (64-bit word, dbl).
    Returns (64-bit result word, 7-bit flags)."""
    I = ins['I']
    op = I & 31
    sp, sq, st, sf = (I >> 12) & 3, (I >> 10) & 3, (I >> 8) & 3, (I >> 6) & 3
    dbl = not ins['SDF']
    n = 64 if dbl else 32
    if op == 0b11000:                              # MOVE P
        w, d = ops['P']
        res = w if d else out_word(w >> 32, False)
        return res, ((res >> 63) & 1) << 6
    if op == 0b11111:                              # LOAD MODE REGISTER
        return 0, 0
    if (I >> 5) & 1:
        return int_alu(op, ins, ops, mode)
    if op > 12:
        return 0, 0
    rm = ins['RM']
    fmt = mode['M0'] | (mode['M1'] << 1)
    alt = mode['M2'] | (mode['M3'] << 1)
    proj = not mode['M5']
    fl = Flags()
    cmp = None
    W = 0
    rfmt = fmt

    def U(name, f=fmt):
        return unpack(opw(ops[name]), f, ops[name][1])

    def special(names, ks):
        """NAN / reserved operands among the used inputs, in P, Q, T order."""
        res = None
        for nm, k in zip(names, ks):
            if k[0] in ('nan', 'resv') and res is None:
                fl.r = 1
                if k[0] == 'nan':
                    res = nan_word(k[1], k[2], ops[nm][1], dbl)
                else:
                    res = opw(ops[nm]) if ops[nm][1] == dbl else 1 << (n - 1)
        if any(k[0] == 'nan' and k[3] for k in ks):
            fl.i = 1
        return res

    P, Q, T = chg(U('P'), sp), chg(U('Q'), sq), chg(U('T'), st)
    if op == 0:                                    # P
        r = special('P', [P])
        if r is None:
            r = inf_word(P[1], dbl) if P[0] == 'inf' else pack(val(P), sgn(P), fmt, dbl, rm, mode, fl)
    elif op in (1, 3):                             # P + T; COMPARE P, T (P + T')
        r = special('PT', [P, T])
        if op == 3:
            if P[0] in ('nan', 'resv') or T[0] in ('nan', 'resv'):
                cmp = (0, 0, 0, 1)
            else:
                a, b = val(P), -val(T)
                cmp = (int(a == b), int(a > b), int(a < b), 0)
        if r is None:
            if P[0] == 'inf' or T[0] == 'inf':
                if P[0] == 'inf' and T[0] == 'inf' and (P[1] != T[1] or proj):
                    fl.i = fl.r = 1
                    r = default_nan(dbl)
                else:
                    r = inf_word(P[1] if P[0] == 'inf' else T[1], dbl)
            else:
                v = val(P) + val(T)
                zs = sgn(P) if (P[0] == 'zero' and T[0] == 'zero' and sgn(P) == sgn(T)) else int(rm == RMI)
                ze = None
                if fmt == IBM:
                    ze = max(exp_field(opw(ops['P']), IBM, ops['P'][1]),
                             exp_field(opw(ops['T']), IBM, ops['T'][1]))
                r = pack(v, zs, fmt, dbl, rm, mode, fl, ibm_zero_e=ze)
    elif op in (2, 8):                             # P * Q; (P * Q) + T
        names = 'PQ' + ('T' if op == 8 else '')
        r = special(names, [P, Q] + ([T] if op == 8 else []))
        if r is None:
            ps = sgn(P) ^ sgn(Q)
            pinf = 'inf' in (P[0], Q[0])
            pzero = 'zero' in (P[0], Q[0])
            if pinf and pzero:
                fl.i = fl.r = 1
                r = default_nan(dbl)
            elif op == 2:
                r = inf_word(ps, dbl) if pinf else pack(val(P) * val(Q), ps, fmt, dbl, rm, mode, fl)
            elif pinf and T[0] == 'inf' and (ps != T[1] or proj):
                fl.i = fl.r = 1
                r = default_nan(dbl)
            elif pinf or T[0] == 'inf':
                r = inf_word(ps if pinf else T[1], dbl)
            else:
                v = val(P) * val(Q) + val(T)
                zs = ps if (pzero and T[0] == 'zero' and ps == sgn(T)) else int(rm == RMI)
                r = pack(v, zs, fmt, dbl, rm, mode, fl)
    elif op in (4, 5):                             # MAX, MIN, LIMIT
        r = special('PT', [P, T])
        if r is None:
            take_p = val(P) >= -val(T)
            W = int(not take_p)
            sel = (P if take_p else chg(T, 1)) if op == 4 else (chg(P, 1) if take_p else T)
            r = inf_word(sel[1], dbl) if sel[0] == 'inf' else \
                pack(val(sel), sgn(sel), fmt, dbl, rm, mode, Flags())
    elif op in (6, 7):                             # CONVERT / SCALE T TO INTEGER
        T = U('T')
        k = 0
        if op == 7:
            k = (exp_field(opw(ops['Q']), fmt, ops['Q'][1]) - fmt_info(fmt, ops['Q'][1])[2]) \
                * (4 if fmt == IBM else 1)
        if T[0] in ('nan', 'resv', 'inf'):
            fl.i = 1
            fl.v = int(T[0] == 'inf')
            fl.r = int(T[0] != 'inf')
            iv = (1 << (n - 1)) - 1 if T[0] == 'inf' and T[1] == 0 else -(1 << (n - 1))
        else:
            v = val(T) * Fr(2) ** k
            m, inex = round_int(abs(v), v < 0, rm)
            iv = -m if v < 0 else m
            fl.x = int(inex)
            if not fits(iv, n):
                fl.v = fl.i = 1
                fl.x = 0
                iv = (1 << (n - 1)) - 1 if v > 0 else -(1 << (n - 1))
        r = wrap(iv, n)
        rfmt = None
    elif op == 9:                                  # ROUND T TO INTEGRAL VALUE
        T = U('T')
        r = special('T', [T])
        if r is None:
            if T[0] == 'inf':
                r = inf_word(T[1], dbl)
            else:
                v = val(T)
                m, inex = round_int(abs(v), v < 0, rm)
                fl.x = int(inex)
                r = pack(Fr(-m if v < 0 else m), sgn(T), fmt, dbl, rm, mode, fl)
    elif op == 10:                                 # RECIPROCAL SEED OF P
        P = U('P')
        r = special('P', [P])
        if r is None:
            if P[0] == 'zero':
                fl.i = 1
                if fmt == IEEE:
                    r = inf_word(P[1], dbl)
                elif fmt == IBM:
                    r = largest(IBM, dbl, P[1])
                else:
                    fl.r = 1
                    r = 1 << (n - 1)
            elif P[0] == 'inf':
                r = P[1] << (n - 1)
            else:
                v = val(P)
                r = pack(Fr(3, 4) * Fr(2) ** -ilog2(abs(v)) * (-1 if v < 0 else 1), 0,
                         fmt, dbl, rm, mode, fl)
    else:                                          # CONVERT TO / FROM ALTERNATE
        src, dst = (fmt, alt) if op == 11 else (alt, fmt)
        T = U('T', src)
        rfmt = dst
        if T[0] in ('nan', 'resv'):
            fl.r = 1
            if dst == IEEE and T[0] == 'nan':
                fl.i = T[3]
                r = nan_word(T[1], T[2], ops['T'][1], dbl)
            elif dst in (DEC_D, DEC_G) and T[0] == 'resv':
                r = 1 << (n - 1)
            else:
                fl.i = 1
                r = default_nan(dbl) if dst == IEEE else (1 << (n - 1)) if dst != IBM \
                    else largest(IBM, dbl, 0)
        elif T[0] == 'inf':
            if dst == IEEE:
                r = inf_word(T[1], dbl)
            else:
                fl.v = fl.x = 1
                if mode['M4'] or dst == IBM:
                    r = largest(dst, dbl, T[1])
                else:
                    fl.r = 1
                    r = 1 << (n - 1)
        else:
            r = pack(val(T), sgn(T), dst, dbl, rm, mode, fl)

    if rfmt is not None:                           # output sign-change block
        s0 = (r >> (n - 1)) & 1
        if op in (0, 4, 5) and sq >= 2:
            ns = (opw(ops['P']) >> (63 if ops['P'][1] else 31)) & 1 if sq == 2 else \
                (opw(ops['T']) >> (63 if ops['T'][1] else 31)) & 1
        else:
            ns = [s0, 1 - s0, 0, 1][sf]
        rk = unpack(r, rfmt, dbl)
        if rk[0] != 'resv' and not (rfmt != IEEE and rk[0] == 'zero'):
            r = (r & ~(1 << (n - 1))) | (ns << (n - 1))
        Z = int(unpack(r, rfmt, dbl)[0] == 'zero')
    else:
        Z = int(r == 0)
    S = (r >> (n - 1)) & 1
    return out_word(r, dbl), fp_flags(op, fmt, S, Z, fl, cmp, W)


def int_alu(op, ins, ops, mode):
    I = ins['I']
    sp, sq, st, sf = (I >> 12) & 3, (I >> 10) & 3, (I >> 8) & 3, (I >> 6) & 3
    dbl = not ins['SDF']
    n = 64 if dbl else 32
    rm = ins['RM']
    fmt = mode['M0'] | (mode['M1'] << 1)
    b = [0] * 7

    def iv(name):
        w, d = ops[name]
        return sx(opw(ops[name]), 64 if d else 32)

    if op in (6, 7):                               # CONVERT / SCALE T TO FLOATING-POINT
        fl = Flags()
        v = Fr(iv('T'))
        if op == 7:
            q = ops['Q']
            v *= Fr(2) ** ((exp_field(opw(q), fmt, q[1]) - fmt_info(fmt, q[1])[2])
                           * (4 if fmt == IBM else 1))
        r = pack(v, 0, fmt, dbl, rm, mode, fl)
        b[6], b[5], b[4] = (r >> (n - 1)) & 1, int(unpack(r, fmt, dbl)[0] == 'zero'), fl.x
        if op == 7:
            b[3], b[2], b[1] = fl.u, fl.v, fl.r
        return out_word(r, dbl), sum(v << i for i, v in enumerate(b))
    P, Q, T = iv('P'), iv('Q'), iv('T')
    V = C = 0
    if op == 0:
        v = ichg(P, sp)
        v = (-abs(v) if (P if sq == 2 else T) < 0 else abs(v)) if sq >= 2 else ichg(v, sf)
        V = int(not fits(v, n))
        res = wrap(v, n)
    elif op in (1, 3):                             # P + T; COMPARE
        def term(x, code):
            base = abs(x) if code >= 2 else x
            inv = code & 1
            return (wrap(~base, n) if inv else wrap(base, n)), inv
        a, ca = term(P, sp)
        c, cc = term(T, st)
        C = ((a + c + ca + cc) >> n) & 1
        pv, tv = ichg(P, sp), ichg(T, st)
        v = pv + tv
        if op == 1:
            v = ichg(v, sf)
        V = int(not fits(v, n))
        res = wrap(v, n)
        if op == 3:
            b[5], b[4], b[3] = int(pv == -tv), int(pv > -tv), int(pv < -tv)
            b[2], b[0], b[6] = V, C, (res >> (n - 1)) & 1
            return out_word(res, dbl), sum(x << i for i, x in enumerate(b))
        b[0] = C
    elif op == 2:                                  # P * Q
        signed = mode['M11']
        pa, qa = wrap(P, n), wrap(Q, n)
        if signed:
            pa, qa = sx(pa, n), sx(qa, n)
        prod = pa * qa
        if mode['M12']:
            prod *= 2
        if mode['M13']:
            m, _ = round_int(Fr(abs(prod), 1 << n), prod < 0, rm)
            v = -m if prod < 0 else m
        else:
            v = prod
        V = int(not (fits(v, n) if signed else 0 <= v < (1 << n)))
        res = wrap(v, n)
    elif op in (4, 5):                             # MAX / MIN
        pv, tv = ichg(P, sp), ichg(T, st)
        take_p = pv >= -tv
        v = (pv if take_p else -tv) if op == 4 else (-pv if take_p else tv)
        v = (-abs(v) if (P if sq == 2 else T) < 0 else abs(v)) if sq >= 2 else ichg(v, sf)
        res = wrap(v, n)
        b[6], b[5], b[3] = (res >> (n - 1)) & 1, int(res == 0), int(not take_p)
        return out_word(res, dbl), sum(x << i for i, x in enumerate(b))
    elif op in (16, 17, 18):
        a, c = wrap(P, n), wrap(T, n)
        res = [a | c, a & c, a ^ c][op - 16]
    elif op in (19, 20, 21):
        # SHIFT P LOGICAL / ARITHMETIC Q PLACES, FUNNEL SHIFT PT Q PLACES. The
        # length is the two's complement number in the LSBs of Q (-64..63
        # double, -32..31 single); positive shifts right, negative left
        # (Am29027 data sheet, the 29K version of this ALU).
        k = 7 if n == 64 else 6
        L = sx(Q & ((1 << k) - 1), k)
        a = wrap(P, n)
        if op == 21:                               # P-T-P, result field on T
            x = (a << 2 * n) | (wrap(T, n) << n) | a
            res = wrap(x >> (n + L), n)
        elif L >= 0:
            res = a >> L if op == 19 else wrap(sx(a, n) >> L, n)
        else:
            res = wrap(a << -L, n)
            V = int(op == 20 and sx(a, n) * (1 << -L) != sx(res, n))
    else:
        return 0, 0
    b[6] = (res >> (n - 1)) & 1
    b[5] = int(res == 0)
    if op in (0, 1, 2, 20):
        b[2] = V
    return out_word(res, dbl), sum(x << i for i, x in enumerate(b))


# ---- constants (Table 3) ------------------------------------------------------
PI = Fr(int('3243F6A8885A308D313198A2E03707344A4093822299F31D', 16), 16 ** 47)
QUIET = dict(M4=0, M6=0, M7=0, M8=0, M9=0)


def constant(k, isint, fmt):
    """Select codes 0010..0111 (k = 2..7): double-precision constants."""
    if isint:
        return wrap([0, -1, 1, 2, 3, -(1 << 63)][k - 2], 64)
    if k == 2:
        return 0
    v = [Fr(1, 2), Fr(1), Fr(2), Fr(3), PI][k - 3]
    return pack(v, 0, fmt, True, RN, QUIET, Flags())


# ---- the chip -----------------------------------------------------------------
FIELDS = ('ENI_n PSEL QSEL TSEL RM I SDF ENR_n ENS_n ENF_n ENRF_n RFSEL FSEL OEF_n OES_n SLAVE '
          'SDR SDS FORCE F_x FL_x R1 S1 R2 S2').split()
TNAMES = ('F', 'F_oe', 'FL', 'FL_oe', 'MSERR')
MAC, MOVE, LDMODE = 0b01000, 0b11000, 0b11111


def mbits(m):
    return {'M%d' % i: (m >> i) & 1 for i in range(21)}


def is_mac(ins):
    return (ins['I'] & 63) == MAC


def is_ldmode(ins):
    return (ins['I'] & 31) == LDMODE


class Chip:
    """Registers: IR, mode, R, S (word, dbl), temps (falling-edge pair used in
    single-cycle input modes, rising-edge pair in double-cycle modes), RF0-7,
    F, status, and the two ALU pipeline registers AB (a pipelined
    multiply-accumulate after its multiply) and BC (an ALU result before
    rounding). None marks a value the stimulus has not yet defined."""

    def __init__(self):
        self.ir = self.mode = self.R = self.S = self.F = self.st = None
        self.tneg = self.tpos = None
        self.rf = [None] * 8
        self.ab = self.bc = None

    def fetch(self, sel, ins):
        if sel == 0:
            return self.R
        if sel == 1:
            return self.S
        if sel < 8:
            return constant(sel, (ins['I'] >> 5) & 1, self.mode & 3), True
        return self.rf[sel - 8]

    def path(self):
        """The ALU result reaching the rounding stage this cycle, and whether a
        pipelined multiply-accumulate in AB is completing."""
        m = self.mode
        if m is None:
            return None, False
        active = (m >> 20) & 1 and self.ab is not None
        if active:
            ab = self.ab
            if ab == 'x' or ab['mode'] != m:
                return None, True
            ins, P, Q = ab['ins'], ab['P'], ab['Q']
        else:
            ins = self.ir
            if ins is None:
                return None, False
            P, Q = self.fetch(ins['PSEL'], ins), self.fetch(ins['QSEL'], ins)
        T = self.fetch(ins['TSEL'], ins)
        if None in (P, Q, T):
            return None, active
        w, fl = alu(ins, dict(P=P, Q=Q, T=T), mbits(m))
        return dict(w=w, fl=fl, sdf=ins['SDF'], mode=m), active

    def result(self):
        """The rounded ALU output Y this cycle (None if undefined)."""
        m = self.mode
        p, active = self.path()
        if m is None:
            return None, p
        if not (m >> 20) & 1 or (not (m >> 19) & 1 and active):
            return p, p
        bc = self.bc
        return (bc if bc is not None and bc['mode'] == m else None), p

    def outputs(self, c, y):
        """Pin values with CLK LOW: F, F_oe, FL, FL_oe, MSERR, internal F, FL."""
        m = self.mode
        if m is None:
            f64 = fl = None
        else:
            f64 = (y['w'] if y else None) if (m >> 17) & 1 else self.F
            fl = (y['fl'] if y else None) if (m >> 18) & 1 else self.st
        f = None if f64 is None else (f64 >> 32 if c['FSEL'] else f64 & M32)
        f_oe = int(not c['OEF_n'] and c['SLAVE'])
        fl_oe = int(not c['OES_n'] and c['SLAVE'])
        f_in = c['F_x'] if c['FORCE'] & 1 else (f if f_oe else 0)
        fl_in = c['FL_x'] if c['FORCE'] & 2 else (fl if fl_oe else 0)
        e = []
        if not c['OEF_n']:
            e.append(None if f is None or f_in is None else int(f_in != f))
        if not c['OES_n']:
            e.append(None if fl is None or fl_in is None else int(fl_in != fl))
        mserr = 1 if 1 in e else (None if None in e else 0)
        return [f, f_oe, fl, fl_oe, mserr], f, fl

    def line(self, c):
        m = self.mode
        # CLK falls: the single-cycle input modes load the temporary registers.
        if m is None:
            self.tneg = None
        elif not (m >> 15) & 1:
            self.tneg = (c['R1'], c['S1'])
        y, p = self.result()
        out = self.outputs(c, y)[0]
        # CLK rises: every register takes its value from before the edge.
        ins = self.ir
        if m is None or ins is None:
            self.ab = None if m is not None and not (m >> 20) & 1 else ('x' if m is None else None)
        elif (m >> 20) & 1 and is_mac(ins):
            self.ab = dict(ins=ins, P=self.fetch(ins['PSEL'], ins), Q=self.fetch(ins['QSEL'], ins), mode=m)
            if None in (self.ab['P'], self.ab['Q']):
                self.ab = 'x'
        else:
            self.ab = None
        nxt = {}
        if not c['ENF_n']:
            nxt['F'] = y['w'] if y else None
        if not c['ENRF_n']:
            self.rf[c['RFSEL']] = (y['w'], not y['sdf']) if y else None
        nxt['st'] = y['fl'] if y else None
        self.bc = p
        # operand router
        if m is None:
            newR = newS = None
            self.tpos = None
        else:
            dbl_cyc = (m >> 15) & 1
            t = self.tpos if dbl_cyc else self.tneg
            if t is None:
                newR = newS = None
            elif (m >> 16) & 1:                     # 64-bit bus
                tw, pw = (t[0] << 32) | t[1], (c['R2'] << 32) | c['S2']
                newR, newS = (tw, pw) if not (m >> 14) & 1 else (pw, tw)
            elif not (m >> 14) & 1:                 # 32-bit bus, LSW first
                newR, newS = (c['R2'] << 32) | t[0], (c['S2'] << 32) | t[1]
            else:                                   # MSW first
                newR, newS = (t[0] << 32) | c['R2'], (t[1] << 32) | c['S2']
            if dbl_cyc:
                self.tpos = (c['R2'], c['S2'])
        if not c['ENR_n']:
            self.R = None if newR is None else (newR, not c['SDR'])
        if not c['ENS_n']:
            self.S = None if newS is None else (newS, not c['SDS'])
        if ins is None:
            self.mode = None
        elif is_ldmode(ins):
            self.mode = c['R2'] & 0x1FFFFF
        if not c['ENI_n']:
            self.ir = dict(PSEL=c['PSEL'], QSEL=c['QSEL'], TSEL=c['TSEL'], RM=c['RM'], I=c['I'],
                           SDF=c['SDF'])
        if 'F' in nxt:
            self.F = nxt['F']
        self.st = nxt['st']
        return out


# ---- stimulus -----------------------------------------------------------------
# Table 4 sign fields (P, Q, T, F) for the core operations with fixed fields;
# None marks a field the operation does not use (any value).
FP_FIXED = {
    3: [(0, None, 1, 0)],
    4: [(0, 0, 1, 0), (2, 0, 3, 0)],
    5: [(1, 0, 0, 0), (3, 0, 2, 0), (3, 2, 2, None)],
    6: [(None, None, 0, 0)], 7: [(None, 0, 0, 0)], 9: [(None, None, 0, 0)],
    10: [(0, None, None, 0)], 11: [(None, None, 0, 0)], 12: [(None, None, 0, 0)],
}
FP_VAR = {0: 'VVxV', 1: 'VxVV', 2: 'VVxV', 8: 'VVVV'}
INT_FIXED = {
    0: [(0, 0, 0, 0), (0, 0, 0, 1), (0, 0, 0, 2), (0, 3, 0, None), (0, 2, 0, None)],
    1: [(0, None, 0, 0), (0, None, 1, 0), (1, None, 0, 0), (0, None, 0, 2), (0, None, 1, 2)],
    2: [(0, 0, None, 0)], 3: [(0, None, 1, 0)], 4: [(0, 0, 1, 0)], 5: [(1, 0, 0, 0)],
    6: [(None, None, 0, 0)], 7: [(None, 0, 0, 0)],
    16: [(None,) * 4], 17: [(None,) * 4], 18: [(None,) * 4],
    19: [(0, 0, None, 0)], 20: [(0, 0, None, 0)], 21: [(0, 0, 0, 0)],
}


def instruction(rng):
    r = rng.random()
    if r < 0.03:
        return MOVE | (rng.getrandbits(1) << 5) | (rng.getrandbits(8) << 6)
    if r < 0.25:
        op = rng.choice(list(INT_FIXED))
        row = rng.choice(INT_FIXED[op])
        isint = 1
    else:
        op = rng.choice([0, 1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 8, 8, 9, 10, 11, 12])
        isint = 0
        if op in FP_VAR:
            row = tuple(rng.randrange(4) if ch == 'V' else None for ch in FP_VAR[op])
        else:
            row = rng.choice(FP_FIXED[op])
    sp, sq, st, sf = (rng.randrange(4) if v is None else v for v in row)
    return (sp << 12) | (sq << 10) | (st << 8) | (sf << 6) | (isint << 5) | op


def rand_mode(rng):
    m = rng.getrandbits(10) & ~(1 << 10)          # M0-M9 (M10 reserved, LOW)
    m |= rng.getrandbits(3) << 11                 # M11-M13
    m |= rng.getrandbits(3) << 14                 # input mode
    m |= int(rng.random() < 0.25) << 17
    m |= int(rng.random() < 0.25) << 18
    m |= rng.choice([0, 0, 2, 3]) << 19
    return m


def fp_half(rng, fmt, top):
    """32 bits of an operand: an SP word or the top word of a DP word (top)."""
    s = rng.getrandbits(1)
    if fmt == IBM:
        e = rng.choice([64, 64, 65, 63, rng.randrange(128), 0, 127])
        f = rng.getrandbits(24)
        if rng.random() < 0.3:
            f >>= rng.randrange(1, 24)
        return (s << 31) | (e << 24) | f
    dbl_e = fmt in (IEEE, DEC_G) and top
    eb = 11 if dbl_e else 8
    mid = (1 << (eb - 1)) - 1
    e = rng.choice([mid, mid, mid + 1, mid - 1, mid + rng.randrange(-30, 30), rng.randrange(1 << eb),
                    0, 1, (1 << eb) - 1, (1 << eb) - 2])
    return (s << 31) | (e << (31 - eb)) | rng.getrandbits(31 - eb)


def bus_word(rng, fmt):
    r = rng.random()
    if r < 0.12:
        return rng.choice([0, 0x80000000, 0x7FFFFFFF, 0xFFFFFFFF, 1, 2, 3])
    if r < 0.24:
        return wrap(rng.randrange(-80, 80), 32)
    if r < 0.32:
        return rng.getrandbits(32)
    if r < 0.45:
        return rng.getrandbits(32) if rng.random() < 0.7 else 0
    return fp_half(rng, fmt if rng.random() < 0.8 else rng.randrange(4), rng.getrandbits(1))


def gen(cycles, seed):
    rng = random.Random(seed)
    chip = Chip()
    mode = None
    for n in range(cycles):
        fmt = (mode or 0) & 3
        c = dict(ENI_n=int(rng.random() < 0.15), PSEL=rng.randrange(16), QSEL=rng.randrange(16),
                 TSEL=rng.randrange(16), RM=rng.randrange(6), I=instruction(rng),
                 SDF=int(rng.random() < 0.35), ENR_n=int(rng.random() < 0.4),
                 ENS_n=int(rng.random() < 0.4), ENF_n=int(rng.random() < 0.3),
                 ENRF_n=int(rng.random() < 0.55), RFSEL=rng.randrange(8), FSEL=rng.getrandbits(1),
                 OEF_n=int(rng.random() < 0.12), OES_n=int(rng.random() < 0.12),
                 SLAVE=int(rng.random() < 0.85), SDR=int(rng.random() < 0.3),
                 SDS=int(rng.random() < 0.3), FORCE=0, F_x=0, FL_x=0,
                 R1=bus_word(rng, fmt), S1=bus_word(rng, fmt), R2=bus_word(rng, fmt), S2=bus_word(rng, fmt))
        if rng.random() < 0.1:                      # nearly equal operands
            c['S2'] = c['R2'] ^ rng.choice([0, 1, 1 << 31, rng.getrandbits(4)])
            c['S1'] = c['R1']
        if c['PSEL'] in range(2, 8) and rng.random() < 0.6:
            c['PSEL'] = 8 + rng.randrange(8)
        if c['TSEL'] in range(2, 8) and rng.random() < 0.6:
            c['TSEL'] = 8 + rng.randrange(8)
        if rng.random() < 0.012:                    # load a new mode
            c.update(ENI_n=0, I=LDMODE | (rng.getrandbits(1) << 5))
        if n == 0:                                  # warm-up: mode, R, S, then RF0-7
            c.update(ENI_n=0, I=LDMODE)
        elif n == 1:
            c.update(ENI_n=0, I=MOVE, PSEL=0, QSEL=0, TSEL=0)
        elif n < 12:
            c.update(ENI_n=1, ENRF_n=0, RFSEL=(n - 4) % 8, ENF_n=0, ENR_n=0, ENS_n=0)
        if chip.ir is not None and is_ldmode(chip.ir):
            m = rand_mode(rng)
            if n == 1:
                m &= ~(3 << 19)                     # first mode: flow-through
            c['R2'] = m
            mode = m
        y, _ = chip.result()
        if y is None:                               # undefined result: store nothing
            c['ENF_n'] = c['ENRF_n'] = 1
        _, f, fl = chip.outputs(c, y)
        driven_f = not c['OEF_n'] and c['SLAVE']
        driven_fl = not c['OES_n'] and c['SLAVE']
        if not driven_f and (rng.random() < 0.9) and f is not None:
            c['FORCE'] |= 1
            c['F_x'] = f if rng.random() < 0.85 else f ^ (1 << rng.randrange(32))
        elif driven_f and rng.random() < 0.03:
            c['FORCE'] |= 1
            c['F_x'] = rng.getrandbits(32)
        if not driven_fl and (rng.random() < 0.9) and fl is not None:
            c['FORCE'] |= 2
            c['FL_x'] = fl if rng.random() < 0.85 else fl ^ (1 << rng.randrange(7))
        elif driven_fl and rng.random() < 0.03:
            c['FORCE'] |= 2
            c['FL_x'] = rng.getrandbits(7)
        chip.line(c)
        print(' '.join('%x' % c[k] for k in FIELDS))


def operand64(rng, fmt):
    """A 64-bit register value and its precision."""
    d = rng.random() < 0.6
    hi, lo = bus_word(rng, fmt), bus_word(rng, fmt) if rng.random() < 0.7 else 0
    if rng.random() < 0.05:                         # integer limits, IBM zeros with exponents
        d = rng.random() < 0.5
        if fmt == IBM and rng.random() < 0.4:
            w = (rng.getrandbits(1) << 63) | (rng.getrandbits(7) << 56)
            return (w if d else (w >> 32 << 32) | (w >> 32)), d
        v = rng.choice([Fr(1 << 31), Fr(1 << 63), Fr((1 << 31) - 1), Fr(1 << 31) + Fr(1, 2),
                        Fr(1 << 31) - Fr(1, 2), Fr(1 << 31) + 1, Fr(1, 2), Fr(3, 2)])
        w = pack(-v if rng.random() < 0.6 else v, 0, fmt, d, RN, QUIET, Flags())
        return (w if d else (w << 32) | w), d
    if rng.random() < 0.08:
        return rng.choice([0, 1 << 63, 0x7FF0000000000000, 0xFFF0000000000000, 0x7FF0000000000001,
                           0x7FF8000000000000, 0x0000000000000001, 0x7FEFFFFFFFFFFFFF, 0x0010000000000000]), True
    return ((hi << 32) | lo) if d else ((hi << 32) | hi), d


def alu_gen(cycles, seed):
    """Flow-through ALU vectors: mode I RM SDF P pdbl Q qdbl T tdbl."""
    rng = random.Random(seed)
    for _ in range(cycles):
        m = rand_mode(rng) & ~(3 << 19)
        fmt = m & 3
        ops = [operand64(rng, fmt) for _ in range(3)]
        if rng.random() < 0.15:                     # nearly equal / opposite operands
            ops[2] = (ops[0][0] ^ rng.choice([0, 1 << 63, 1, 1 << 32]), ops[0][1])
        if fmt == IBM and rng.random() < 0.05:      # IBM zeros with exponents (significance mask)
            ops[0] = ((rng.getrandbits(1) << 63) | (rng.getrandbits(7) << 56), True)
            ops[2] = ((rng.getrandbits(1) << 63) | (rng.getrandbits(7) << 56), True)
        if rng.random() < 0.1:                      # small integers and shift counts
            ops[1] = (wrap(rng.randrange(-70, 70), 64), True)
        print('%x %x %x %x %x %x %x %x %x %x' % (m, instruction(rng), rng.randrange(6), int(rng.random() < 0.35),
              ops[0][0], ops[0][1], ops[1][0], ops[1][1], ops[2][0], ops[2][1]))


def alu_check(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    bad = 0
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        m, I, rm, sdf, p, pd, q, qd, t, td = (int(v, 16) for v in sl)
        ins = dict(I=I, RM=rm, SDF=sdf)
        want = alu(ins, dict(P=(p, pd), Q=(q, qd), T=(t, td)), mbits(m))
        got = tuple(None if set(v) & set('xXzZ') else int(v, 16) for v in tl)
        if tuple(want) != got:
            bad += 1
            if bad <= 15:
                print('alu line %d mode %06x I %04x (op %d%s) rm %d sdf %d P %016x/%d Q %016x/%d T %016x/%d: '
                      'want %016x %02x got %s %s' % (n, m, I, I & 31, ' int' if I & 32 else '', rm, sdf, p, pd,
                                                    q, qd, t, td, want[0], want[1],
                                                    *('x' if g is None else '%x' % g for g in got)))
    print('am29327 alu: %d operations, %d mismatches' % (len(T), bad))
    return 1 if bad else 0


def read_lines(path):
    with open(path) as f:
        return [l.split() for l in f if l.strip() and not l.startswith('#')]


def check(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    chip = Chip()
    bad = 0
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        c = {k: int(v, 16) for k, v in zip(FIELDS, sl)}
        ins = chip.ir
        want = chip.line(c)
        got = [None if set(v) & set('xXzZ') else int(v, 16) for v in tl]
        diff = [(a, b, g) for a, b, g in zip(TNAMES, want, got) if b is not None and b != g]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29327 line %d (IR %s mode %s): %s' % (
                    n, ins and '%04x/%x/%x/%x rm%d sdf%d' % (ins['I'], ins['PSEL'], ins['QSEL'], ins['TSEL'],
                                                            ins['RM'], ins['SDF']),
                    None if chip.mode is None else '%06x' % chip.mode,
                    ', '.join('%s want %x got %s' % (a, b, 'x' if g is None else '%x' % g)
                              for a, b, g in diff)))
    if len(S) != len(T):
        print('am29327: %d stimulus lines, %d trace lines' % (len(S), len(T)))
        bad += 1
    print('am29327: %d cycles, %d mismatches' % (len(T), bad))
    return 1 if bad else 0


# ---- selftest -----------------------------------------------------------------
def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def f64(x):
    return struct.unpack('<Q', struct.pack('<d', x))[0]


def d64(w):
    return struct.unpack('<d', struct.pack('<Q', w))[0]


def selftest():
    errors = 0

    def expect(what, got, want):
        nonlocal errors
        if got != want:
            errors += 1
            if errors <= 30:
                print('selftest %s: got %s want %s' % (what, got, want))

    def M(**kw):
        d = mbits(0)
        d.update(kw)
        return d

    def fp(op, P, Q=0, T=0, rm=RN, sdf=0, dp=(1, 1, 1), sp=0, sq=0, st=0, sf=0, isint=0, mode=None):
        ins = dict(I=(sp << 12) | (sq << 10) | (st << 8) | (sf << 6) | (isint << 5) | op, RM=rm, SDF=sdf)
        sw = lambda w, d: w if d else (w << 32) | w
        ops = dict(P=(sw(P, dp[0]), dp[0]), Q=(sw(Q, dp[1]), dp[1]), T=(sw(T, dp[2]), dp[2]))
        w, fl = alu(ins, ops, mode or M())
        return (w if not sdf else w >> 32), fl

    # format examples (Appendix A)
    expect('IEEE 1.0 DP', fp(0, f64(1.0))[0], 0x3FF0000000000000)
    expect('pi IEEE', constant(7, 0, IEEE), f64(3.141592653589793))
    expect('IBM 1.0 SP', pack(Fr(1), 0, IBM, False, RN, M(), Flags()), 0x41100000)
    expect('IBM -118.625 SP', pack(Fr(-118625, 1000), 0, IBM, False, RN, M(), Flags()), 0xC276A000)
    expect('DEC F 1.0', pack(Fr(1), 0, DEC_D, False, RN, M(), Flags()), 0x40800000)
    expect('DEC G 1.0', pack(Fr(1), 0, DEC_G, True, RN, M(), Flags()), 0x4010000000000000)
    expect('DEC D 1.0', pack(Fr(1), 0, DEC_D, True, RN, M(), Flags()), 0x4080000000000000)
    for fmt in range(4):
        for dbl in (0, 1):
            for v in (Fr(1), Fr(-3, 7), Fr(10) ** 20, Fr(1, 10 ** 15), PI):
                w = pack(v, 0, fmt, dbl, RN, M(), Flags())
                k = unpack(w, fmt, dbl)
                expect('round trip %d %d %s' % (fmt, dbl, v), k[0], 'num')
                expect('error %d %d %s' % (fmt, dbl, v), abs(k[1] - v) / abs(v) <= Fr(1, 1 << 20), True)
    # IEEE double arithmetic against the host
    rng = random.Random(5)
    for _ in range(3000):
        a = (rng.getrandbits(1) << 63) | (rng.randrange(900, 1150) << 52) | rng.getrandbits(52)
        b = (rng.getrandbits(1) << 63) | (rng.randrange(900, 1150) << 52) | rng.getrandbits(52)
        expect('mul %x*%x' % (a, b), fp(2, a, b)[0], f64(d64(a) * d64(b)))
        expect('add %x+%x' % (a, b), fp(1, a, T=b)[0], f64(d64(a) + d64(b)))
        expect('sub %x-%x' % (a, b), fp(1, a, T=b, st=1)[0], f64(d64(a) - d64(b)))
        expect('to SP %x' % a, fp(0, a, sdf=1)[0], f32(d64(a)))
        sa, sb = a >> 32, b >> 32
        fa, fb = struct.unpack('<f', struct.pack('<I', sa))[0], struct.unpack('<f', struct.pack('<I', sb))[0]
        expect('SP mul', fp(2, sa, sb, sdf=1, dp=(0, 0, 0))[0], f32(fa * fb))
        # fused multiply-add: exact (P*Q)+T rounded once
        t = fp(8, a, b, a ^ (1 << 63))[0]
        want = pack(unpack(a, IEEE, 1)[1] * unpack(b, IEEE, 1)[1] - unpack(a, IEEE, 1)[1], 0, IEEE, 1,
                    RN, M(), Flags())
        expect('mac', t, want)
    # subnormal results and gradual underflow
    expect('denormal', fp(2, f64(2.0 ** -1000), f64(2.0 ** -50))[0], f64(2.0 ** -1050))
    expect('denormal U', fp(2, f64(2.0 ** -1000), f64((1 + 2.0 ** -52) * 2.0 ** -50))[1] & 0b0011000, 0b0011000)
    expect('sudden', fp(2, f64(2.0 ** -1000), f64(2.0 ** -50), mode=M(M7=1))[0], 0)
    expect('trap U', fp(2, f64(2.0 ** -1000), f64(2.0 ** -50), mode=M(M6=1))[0], f64(2.0 ** (1536 - 1050)))
    expect('overflow', fp(2, f64(2.0 ** 1000), f64(2.0 ** 50)), (0x7FF0000000000000, 0b0010100))
    expect('saturate', fp(2, f64(2.0 ** 1000), f64(2.0 ** 50), mode=M(M4=1))[0], 0x7FEFFFFFFFFFFFFF)
    expect('trap V', fp(2, f64(2.0 ** 1000), f64(2.0 ** 50), mode=M(M6=1))[0], f64(2.0 ** (1050 - 1536)))
    # Am29027 Appendix C: trapped double-to-single overflow, round to nearest
    expect('trap D->S (Am29027 App. C)', fp(0, 0x52B123456789ABCD, sdf=1, mode=M(M6=1)),
           (0x75891A2B, 0b0010100))
    # NANs, invalid operations, infinities
    inf = 0x7FF0000000000000
    expect('inf-inf', fp(1, inf, T=inf, st=1), (0x7FF8000000000000, 0b0000011))
    expect('inf+inf projective', fp(1, inf, T=inf)[0], 0x7FF8000000000000)
    expect('inf+inf affine', fp(1, inf, T=inf, mode=M(M5=1))[0], inf)
    expect('0*inf', fp(2, 0, inf)[1] & 3, 3)
    expect('sNAN', fp(1, 0x7FF0000000000001, T=f64(1.0)), (0x7FF8000000000001, 0b0000011))
    expect('qNAN SP->DP', fp(1, 0x7FC00001, T=f64(1.0), dp=(0, 1, 1))[0], 0x7FF8000020000000)
    # rounding modes on integers
    for rm, want in ((RN, -2), (RMI, -3), (RPI, -2), (RZ, -2), (RND, -3), (RAZ, -3)):
        expect('cvt -2.5 rm %d' % rm, fp(6, 0, T=f64(-2.5), rm=rm)[0], wrap(want, 64))
    expect('cvt 2^63', fp(6, 0, T=f64(2.0 ** 63))[1] & 0b0000101, 0b0000101)
    expect('scale 3*2^4', fp(7, 0, Q=f64(16.0), T=f64(3.0))[0], 48)
    expect('round 2.5', fp(9, 0, T=f64(2.5))[0], f64(2.0))
    expect('round -0.4', fp(9, 0, T=f64(-0.4))[0], f64(-0.0))
    # compare and max/min
    expect('cmp 1,2', fp(3, f64(1.0), T=f64(2.0), st=1)[1] & 0x3F, 0b001000)
    expect('cmp NAN', fp(3, 0x7FF8000000000000, T=f64(2.0), st=1)[1] & 0x3F, 0b000110)
    expect('max', fp(4, f64(-1.0), T=f64(2.0), st=1)[0], f64(2.0))
    expect('min', fp(5, f64(-1.0), T=f64(2.0), sp=1)[0], f64(-1.0))
    expect('limit', fp(5, f64(-5.0), sq=2, T=f64(2.0), sp=3, st=2)[0], f64(-2.0))
    # alternate formats
    expect('IEEE->IBM 1.0', fp(11, f64(1.0), T=f64(1.0), mode=M(M2=1, M3=1))[0], 0x4110000000000000)
    expect('IBM->IEEE', fp(12, 0, T=0xC276A00000000000, mode=M(M2=1, M3=1))[0], f64(-118.625))
    # reciprocal seed is within the iteration counts' reach
    for v in (1.0, 1.5, 1.99, 3.0, 1e-300):
        s = d64(fp(10, f64(v))[0])
        expect('recip %g' % v, abs(s * v - 1) <= 0.5, True)
    # integers
    I = lambda op, P, Q=0, T=0, mode=None, **kw: fp(op, wrap(P, 64), wrap(Q, 64), wrap(T, 64), isint=1,
                                                       mode=mode, **kw)
    expect('int add carry', I(1, -1, T=1), (0, 0b0100001))
    expect('int sub', I(1, 5, T=7, st=1)[0], wrap(-2, 64))
    expect('int ovf', I(1, (1 << 63) - 1, T=1)[1] & 0b0000100, 0b0000100)
    expect('int mul', I(2, -3, 5, mode=M(M11=1))[0], wrap(-15, 64))
    expect('int mul hi', I(2, 1 << 62, 8, mode=M(M13=1))[0], 2)
    expect('shl', I(19, 1, -4)[0], 16)
    expect('shr', I(19, -16, 2)[0], wrap(-16, 64) >> 2)
    expect('sar', I(20, -16, 2)[0], wrap(-4, 64))
    expect('shift length from Q LSBs', I(19, 1, 0x80 - 4)[0], 16)
    expect('shl 64', I(19, 1, -64)[0], 0)
    expect('funnel right', I(21, 0x18, 4, T=1 << 4)[0], (0x8 << 60) | 1)
    expect('funnel left', I(21, 1 << 63, -4, T=1)[0], 0x18)
    expect('funnel -64', I(21, 5, -64, T=7)[0], 5)
    expect('int->fp', I(6, 0, T=-3)[0], f64(-3.0))
    expect('int cmp', I(3, 3, T=3, st=1)[1] & 0x3F, 0b100001)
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
    if cmd == 'agen':
        alu_gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'acheck':
        return alu_check(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
