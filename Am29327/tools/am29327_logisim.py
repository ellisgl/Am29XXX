#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29C327, block level
(logisim/am29327.circ).

One subcircuit per RTL module (rtl/am29327_<unit>.v). The floating-point
datapath is the RTL's arithmetic drawn with Logisim's adders, 64 x 64
multiplier, shifters, comparators and bit finders (leading zeros). Values
wider than 64 bits (the 112-bit product, the adder's 116-bit sum, the
128-bit frame, the 256-bit rounding windows) are carried as 64-bit words
by tools/logisim/wide.py: chained adders, word-by-word comparators, and
shifters that build each output word from two input words.

Two tests run against the reference model (tools/am29327_model.py):
  1. the am29327_alu subcircuit alone, flow-through (as tb/tb_am29327_alu.v,
     on the model's alu_gen stimulus), to reach the arithmetic directly;
  2. the whole chip on the model's random stimulus, four rows per line as in
     tb/tb_am29327.v: controls with R1/S1 and CLK HIGH, CLK falls, R2/S2 and
     the F/FL bus inputs, outputs checked with CLK LOW, CLK rises.

Usage: LOGISIM_JAR=... am29327_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import wide as W  # noqa: E402
import am29327_model as model  # noqa: E402

M64 = (1 << 64) - 1


# ----------------------------------------------------------------- helpers
def K(c, v, w=1):
    return c.const(v & ((1 << w) - 1), w)


def cmpk(c, a, w, kind, v, signed=False):
    """a <kind> constant v (kind gt, eq, lt)."""
    o = c.tmp(kind)
    c.add('Comparator', [('width', w), ('mode', 'twosComplement' if signed else 'unsigned')],
          a=a, b=K(c, v, w), **{kind: o})
    return o


def cmpn(c, a, b, w, kind, signed=False):
    o = c.tmp(kind)
    c.add('Comparator', [('width', w), ('mode', 'twosComplement' if signed else 'unsigned')],
          a=a, b=b, **{kind: o})
    return o


def add(c, a, b, w, sub=False, cin=None, cout=None, out=None):
    o = out or c.tmp('s')
    conn = dict(a=a, b=b, out=o)
    if cin is not None:
        conn['cin'] = cin
    if cout is not None:
        conn['cout'] = cout
    c.add('Subtractor' if sub else 'Adder', [('width', w)], **conn)
    return o


def shift(c, x, d, w, kind, out=None):
    o = out or c.tmp('sh')
    c.add('Shifter', [('width', w), ('shift', kind)], out=o, dist=d, **{'in': x})
    return o


def nz(c, x, w):
    return c.NOT(cmpk(c, x, w, 'eq', 0)) if w > 1 else x


def ext(c, n, w, to, sign=None):
    """n (w bits) zero- or sign-extended (sign: its top bit net) to `to` bits."""
    if sign is None:
        return c.join([n, K(c, 0, to - w)], [w, to - w])
    return c.join([n] + [sign] * (to - w), [w] + [1] * (to - w))


def chain(c, cases, default, width):
    """cases [(cond, value)] in priority order, else default."""
    v = default
    for cond, val in reversed(cases):
        v = c.mux(cond, [v, val], width=width)
    return v


def wchain(c, cases, default):
    v = default
    for cond, val in reversed(cases):
        v = W.mux(c, cond, [v, val])
    return v


def up(c, rm, s, lsb, g, st):
    """The RTL's rounding increment for mode rm."""
    gs = c.OR(g, st)
    return c.mux(rm, [c.AND(g, c.OR(st, lsb)), c.AND(s, gs), c.AND(c.NOT(s), gs), K(c, 0),
                      g, gs, K(c, 0), K(c, 0)])


def buf(c, n, out, w=1):
    c.add('Buffer', [('width', w)], out=out, **{'in': n})


def top_round(c, hi, lo_nz, n):
    """For a frame whose top word is hi (lo_nz: any 1 below it), the top n
    bits (n a 6-bit net, 1..63) as an integer, the guard bit below them and
    the sticky OR of everything under the guard."""
    kept = shift(c, hi, add(c, K(c, 0, 6), n, 6, sub=True), 64, 'lr')
    g = c.bits(shift(c, hi, c.NOT(n, width=6), 64, 'lr'), 64, [(0, 0)])[0]
    below = shift(c, hi, add(c, n, K(c, 1, 6), 6), 64, 'll')
    return kept, g, c.OR(lo_nz, nz(c, below, 64))


# -------------------------------------------------------------- unpacking
def unpack(p):
    c = p.circuit('am29327_unpack', 'unpack')
    c.input('w', 64), c.input('dbl'), c.input('fmt', 2)
    c.output('cls', 3), c.output('sign'), c.output('E', 14), c.output('M', 56)
    c.output('snan'), c.output('nanf', 52), c.output('texp', 14), c.output('ibme', 7)
    c.output('ow', 64)
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    (w63, e8, e11, e7, f23, f52, w54, w51, f55, f24, f56, hi) = c.bits('w', 64, [
        (63, 63), (55, 62), (52, 62), (56, 62), (32, 54), (0, 51), (54, 54), (51, 51),
        (0, 54), (32, 55), (0, 55), (32, 63)])
    buf(c, w63, 'sign')
    buf(c, e7, 'ibme', 7)
    c.mux('dbl', [c.join([hi, k(0, 32)], [32, 32]), 'w'], out='ow', width=64)
    e8ff, e8z = cmpk(c, e8, 8, 'eq', 255), cmpk(c, e8, 8, 'eq', 0)
    e11ff, e11z = cmpk(c, e11, 11, 'eq', 2047), cmpk(c, e11, 11, 'eq', 0)
    f23z, f52z = cmpk(c, f23, 23, 'eq', 0), cmpk(c, f52, 52, 'eq', 0)
    tx_s = add(c, ext(c, e8, 8, 14), k(127, 14), 14, sub=True)
    tx_d = add(c, ext(c, e11, 11, 14), k(1023, 14), 14, sub=True)
    tx_f = add(c, ext(c, e8, 8, 14), k(128, 14), 14, sub=True)
    tx_g = add(c, ext(c, e11, 11, 14), k(1024, 14), 14, sub=True)
    tx_i = add(c, ext(c, e7, 7, 14), k(64, 14), 14, sub=True)
    z56 = k(0, 56)
    raw_s = c.mux(e8ff, [c.join([k(0, 32), f23, c.NOT(e8z)], [32, 23, 1]), z56], width=56)
    raw_d = c.mux(e11ff, [c.join([k(0, 3), f52, c.NOT(e11z)], [3, 52, 1]), z56], width=56)
    raw_f = c.mux('dbl', [c.join([k(0, 32), f23, k(1)], [32, 23, 1]),
                          c.join([f55, k(1)], [55, 1])], width=56)
    raw_g = c.join([k(0, 3), f52, k(1)], [3, 52, 1])
    raw_i = c.mux('dbl', [c.join([k(0, 32), f24], [32, 24]), f56], width=56)
    eb_s = c.mux(e8ff, [c.mux(e8z, [tx_s, k(-126, 14)], width=14), k(0, 14)], width=14)
    eb_d = c.mux(e11ff, [c.mux(e11z, [tx_d, k(-1022, 14)], width=14), k(0, 14)], width=14)
    eb_f = add(c, tx_f, k(1, 14), 14, sub=True)
    eb_g = add(c, tx_g, k(1, 14), 14, sub=True)
    eb_i = add(c, c.join([k(0, 2), c.bits(tx_i, 14, [(0, 11)])[0]], [2, 12]), k(1, 14), 14,
               sub=True)
    nf23, nf52 = c.NOT(f23z), c.NOT(f52z)
    cls_s = c.mux(e8ff, [c.mux(e8z, [k(1, 3), c.join([nf23, k(0, 2)], [1, 2])], width=3),
                         c.join([nf23, k(1), k(0)], [1, 1, 1])], width=3)
    cls_d = c.mux(e11ff, [c.mux(e11z, [k(1, 3), c.join([nf52, k(0, 2)], [1, 2])], width=3),
                          c.join([nf52, k(1), k(0)], [1, 1, 1])], width=3)
    dz = c.mux(w63, [k(0, 3), k(4, 3)], width=3)
    cls_f = c.mux(e8z, [k(1, 3), dz], width=3)
    cls_g = c.mux(e11z, [k(1, 3), dz], width=3)
    cls_i = c.join([nz(c, raw_i, 56), k(0, 2)], [1, 2])
    idx = c.mux('fmt', [c.join(['dbl', k(0, 2)], [1, 2]), k(2, 3),
                        c.join(['dbl', k(1), k(0)], [1, 1, 1]), k(4, 3)], width=3)

    def pick(cands, w, out=None):
        return c.mux(idx, cands, out=out, width=w, selw=3)
    pick([tx_s, tx_d, tx_f, tx_g, tx_i], 14, 'texp')
    raw = pick([raw_s, raw_d, raw_f, raw_g, raw_i], 56)
    eb = pick([eb_s, eb_d, eb_f, eb_g, eb_i], 14)
    norm = pick([e8z, e11z, k(0), k(0), k(1)], 1)
    pick([cls_s, cls_d, cls_f, cls_g, cls_i], 3, 'cls')
    pick([c.AND(e8ff, c.NOT(w54)), c.AND(e11ff, c.NOT(w51)), k(0), k(0), k(0)], 1, 'snan')
    pick([c.mux(e8ff, [k(0, 52), c.join([k(0, 29), f23], [29, 23])], width=52),
          c.mux(e11ff, [k(0, 52), f52], width=52), k(0, 52), k(0, 52), k(0, 52)], 52, 'nanf')
    present, index = W.high1(c, raw, 56)
    lz = c.mux(c.AND(norm, present), [k(0, 6), add(c, k(55, 6), index, 6, sub=True)], width=6)
    shift(c, raw, lz, 56, 'll', out='M')
    add(c, eb, ext(c, lz, 6, 14), 14, sub=True, out='E')
    return c


# ------------------------------------------------------- integer rounding
def int_round(p):
    c = p.circuit('am29327_int_round', 'int_round')
    c.input('s'), c.input('E', 14), c.input('sig', 56), c.input('rm', 3)
    c.output('m_lo', 64), c.output('m_hi'), c.output('inexact'), c.output('big')
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    c.add('Comparator', [('width', 14), ('mode', 'twosComplement')], a='E', b=k(63, 14), gt='big')
    lt = cmpk(c, 'E', 14, 'lt', -128, True)
    sh = c.mux(lt, [add(c, k(127, 8), c.bits('E', 14, [(0, 7)])[0], 8, sub=True), k(255, 8)],
               width=8)
    x = W.cat(W.zero(c, 200), W.of('sig', 56))                    # {sig, 200'b0}
    e = W.shr(c, x, sh, 8)
    g, lsb = W.bit(c, e, 127), W.bit(c, e, 128)
    st = W.nz(c, W.sl(c, e, 0, 126))
    add(c, W.net(c, W.sl(c, e, 128, 191)), k(0, 64), 64, cin=up(c, 'rm', 's', lsb, g, st),
        out='m_lo', cout='m_hi')
    c.OR(g, st, out='inexact')
    return c


# ------------------------------------------------------ floating-point add
def adder(p):
    c = p.circuit('am29327_adder', 'adder')
    for s in 'ab':
        c.input(s + 's'), c.input(s + 'e', 14), c.input(s + 'm_lo', 64), c.input(s + 'm_hi', 48)
        c.input(s + 'z')
    c.output('s'), c.output('E', 14), c.output('F_lo', 64), c.output('F_hi', 64), c.output('z')
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    am = W.cat(W.of('am_lo', 64), W.of('am_hi', 48))
    bm = W.cat(W.of('bm_lo', 64), W.of('bm_hi', 48))
    swap = cmpn(c, 'be', 'ae', 14, 'gt', True)
    hs, ls = c.mux(swap, ['as', 'bs']), c.mux(swap, ['bs', 'as'])
    he = c.mux(swap, ['ae', 'be'], width=14)
    hm, lm = W.mux(c, swap, [am, bm]), W.mux(c, swap, [bm, am])
    d = c.mux(swap, [add(c, 'ae', 'be', 14, sub=True), add(c, 'be', 'ae', 14, sub=True)],
              width=14)
    sh = c.mux(cmpk(c, d, 14, 'gt', 127, True), [c.bits(d, 14, [(0, 6)])[0], k(127, 7)],
               width=7)
    x = W.cat(W.zero(c, 3), lm, W.zero(c, 1))                     # {1'b0, lm, 3'b0}
    main = W.shr(c, x, sh, 7)
    lost = W.dropped(c, x, sh, 7)
    wb = W.cat(W.of(c.OR(W.bit(c, main, 0), lost), 1), W.sl(c, main, 1, 115), W.zero(c, 1))
    wa = W.cat(W.zero(c, 3), hm, W.zero(c, 2))
    eff = c.XOR(hs, ls)
    total = W.mux(c, eff, [W.add(c, wa, wb), W.add(c, wa, wb, sub=True)])
    negs = W.bit(c, total, 116)
    sumv = W.sl(c, W.mux(c, negs, [total, W.neg(c, total)]), 0, 115)
    s0 = c.mux(negs, [hs, ls])
    hp, hidx = W.high1(c, W.net(c, W.sl(c, sumv, 64, 115)), 52)
    lp, lidx = W.high1(c, W.net(c, W.sl(c, sumv, 0, 63)), 64)
    lz = chain(c, [(hp, add(c, k(51, 7), ext(c, hidx, 6, 7), 7, sub=True)),
                   (lp, add(c, k(115, 7), ext(c, lidx, 6, 7), 7, sub=True))], k(0, 7), 7)
    fsh = W.sl(c, W.shl(c, W.cat(sumv, W.zero(c, 12)), lz, 7), 0, 115)
    F0 = W.cat(W.zero(c, 12), fsh)
    E0 = add(c, add(c, he, k(1, 14), 14), ext(c, lz, 7, 14), 14, sub=True)
    z0 = c.NOR(hp, lp)
    only_a = c.AND('bz', c.NOT('az'))                             # b is zero: a's value
    only_b = c.AND('az', c.NOT('bz'))
    sel = c.join([only_b, only_a], [1, 1])
    c.mux(sel, [s0, 'bs', 'as'], out='s', selw=2)
    c.mux(sel, [E0, 'be', 'ae'], out='E', width=14, selw=2)
    F = W.mux(c, sel, [F0, W.cat(W.zero(c, 16), bm), W.cat(W.zero(c, 16), am)], selw=2)
    (flo, _), (fhi, _) = W.words(c, F)
    buf(c, flo, 'F_lo', 64)
    buf(c, fhi, 'F_hi', 64)
    c.expr('~az & ~bz & %s | az & bz' % z0, out='z')
    return c


# ---------------------------------------------------------- integer unit
def int_unit(p):
    c = p.circuit('am29327_int_unit', 'int_unit')
    c.input('I', 14), c.input('rm', 3), c.input('dbl'), c.input('M11'), c.input('M12')
    c.input('M13'), c.input('P', 64), c.input('Q', 64), c.input('T', 64)
    c.input('prod_lo', 64), c.input('prod_hi', 64), c.input('pneg')
    c.output('w', 64), c.output('fl', 7)
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    op, sf, st, sq, sp = c.bits('I', 14, [(0, 4), (6, 7), (8, 9), (10, 11), (12, 13)])
    sq1, sq0 = c.bits(sq, 2, [(1, 1), (0, 0)])
    P63, P31, P32, Pw = c.bits('P', 64, [(63, 63), (31, 31), (0, 31), (0, 63)])
    T63, T32 = c.bits('T', 64, [(63, 63), (0, 31)])
    Q63 = c.bits('Q', 64, [(63, 63)])[0]
    dec = {i: cmpk(c, op, 5, 'eq', i) for i in (0, 1, 2, 3, 4, 5, 20)}

    def sx68(n, s):
        return W.cat(W.of(n, 64), W.of(c.join([s] * 4, [1] * 4), 4))

    pv, tv = sx68('P', P63), sx68('T', T63)

    def chs(x, code):
        n = W.neg(c, x)
        s = W.bit(c, x, 67)
        return W.mux(c, code, [x, n, W.mux(c, s, [x, n]), W.mux(c, s, [n, x])])

    A, B = chs(pv, sp), chs(tv, st)
    S = W.add(c, A, B)
    S67 = W.bit(c, S, 67)
    takep = c.NOT(S67)
    v45 = W.mux(c, c.join([takep, dec[5]], [1, 1]), [W.neg(c, B), A, B, W.neg(c, A)])
    refneg = c.mux(cmpk(c, sq, 2, 'eq', 2), [T63, P63])
    fixcode = c.mux(sq1, [sf, c.join([refneg, k(1)], [1, 1])], width=2)
    vfix = chs(W.mux(c, dec[0], [v45, A]), fixcode)
    v = W.mux(c, c.bits(op, 5, [(0, 2)])[0], [vfix, chs(S, sf), vfix, S, vfix, vfix],
              selw=3)
    top5 = W.net(c, W.sl(c, v, 63, 67))
    top37 = W.net(c, W.sl(c, v, 31, 67))
    fits = c.mux('dbl', [c.OR(cmpk(c, top37, 37, 'eq', 0), cmpk(c, top37, 37, 'eq', -1)),
                         c.OR(cmpk(c, top5, 5, 'eq', 0), cmpk(c, top5, 5, 'eq', -1))])
    vf_v = c.NOT(fits)
    # carry flag of P + T (ops 1, 3)
    a = W.net(c, W.sl(c, W.mux(c, c.bits(sp, 2, [(1, 1)])[0], [pv, W.mux(c, W.bit(c, pv, 67),
                                                                          [pv, W.neg(c, pv)])]),
                      0, 63))
    cc = W.net(c, W.sl(c, W.mux(c, c.bits(st, 2, [(1, 1)])[0], [tv, W.mux(c, W.bit(c, tv, 67),
                                                                           [tv, W.neg(c, tv)])]),
                       0, 63))
    ca, cc0 = c.bits(sp, 2, [(0, 0)])[0], c.bits(st, 2, [(0, 0)])[0]
    an = c.mux(ca, [a, c.NOT(a, width=64)], width=64)
    cn = c.mux(cc0, [cc, c.NOT(cc, width=64)], width=64)
    c1, c2 = c.tmp('c'), c.tmp('c')
    s1 = add(c, an, cn, 64, cin=ca, cout=c1)
    add(c, s1, k(0, 64), 64, cin=cc0, cout=c2)
    d1, d2 = c.tmp('c'), c.tmp('c')
    s1s = add(c, c.bits(an, 64, [(0, 31)])[0], c.bits(cn, 64, [(0, 31)])[0], 32, cin=ca, cout=d1)
    add(c, s1s, k(0, 32), 32, cin=cc0, cout=d2)
    cf = c.mux('dbl', [c.XOR(d1, d2), c.XOR(c1, c2)])
    # op 2: product, format adjust, rounding, overflow
    prod = W.cat(W.of('prod_lo', 64), W.of('prod_hi', 64))
    mag = W.mux(c, 'M12', [W.cat(prod, W.zero(c, 1)), W.cat(W.zero(c, 1), prod)])
    mqs = W.mux(c, 'dbl', [W.cat(W.sl(c, mag, 32, 128), W.zero(c, 32)),
                           W.cat(W.sl(c, mag, 64, 128), W.zero(c, 64))])
    g = c.mux('dbl', [W.bit(c, mag, 31), W.bit(c, mag, 63)])
    sticky = c.mux('dbl', [W.nz(c, W.sl(c, mag, 0, 30)), W.nz(c, W.sl(c, mag, 0, 62))])
    u = up(c, 'rm', 'pneg', W.bit(c, mqs, 0), g, sticky)
    mq = W.mux(c, 'M13', [mag, W.add(c, mqs, W.zero(c, 129), cin=u)])
    a64 = W.nz(c, W.sl(c, mq, 64, 128))
    a32 = c.OR(a64, W.nz(c, W.sl(c, mq, 32, 63)))
    b63, b31 = W.bit(c, mq, 63), W.bit(c, mq, 31)
    lo63, lo31 = W.nz(c, W.sl(c, mq, 0, 62)), W.nz(c, W.sl(c, mq, 0, 30))
    ovf_s = c.mux('dbl', [c.mux('pneg', [c.OR(a32, b31), c.OR(a32, c.AND(b31, lo31))]),
                          c.mux('pneg', [c.OR(a64, b63), c.OR(a64, c.AND(b63, lo63))])])
    ovf_u = c.OR(c.AND('pneg', W.nz(c, mq)), c.mux('dbl', [a32, a64]))
    ovf2 = c.mux('M11', [ovf_u, ovf_s])
    mq64 = W.net(c, W.sl(c, mq, 0, 63))
    res2 = c.mux('pneg', [mq64, add(c, k(0, 64), mq64, 64, sub=True)], width=64)
    # ops 19, 20: shifts; 21: funnel shift
    qmag = c.mux(Q63, ['Q', add(c, k(0, 64), 'Q', 64, sub=True)], width=64)
    lim = c.mux('dbl', [k(32, 64), k(64, 64)], width=64)
    sh = c.mux(cmpn(c, qmag, lim, 64, 'gt'), [c.bits(qmag, 64, [(0, 6)])[0],
                                              c.bits(lim, 64, [(0, 6)])[0]], width=7)
    sh6, sh5, sh60, sh40 = c.bits(sh, 7, [(6, 6), (5, 5), (0, 5), (0, 4)])
    av = c.mux('dbl', [ext(c, P32, 32, 64), 'P'], width=64)
    left = c.mux(sh6, [shift(c, av, sh60, 64, 'll'), k(0, 64)], width=64)
    r19 = c.mux(sh6, [shift(c, av, sh60, 64, 'lr'), k(0, 64)], width=64)
    ar64 = shift(c, 'P', c.mux(sh6, [sh60, k(63, 6)], width=6), 64, 'ar')
    ar32 = ext(c, shift(c, P32, c.mux(sh5, [sh40, k(31, 5)], width=5), 32, 'ar'), 32, 64)
    r20 = c.mux('dbl', [ar32, ar64], width=64)
    u64 = shift(c, 'P', c.NOT(sh60, width=6), 64, 'ar')
    u32 = shift(c, P32, c.NOT(sh40, width=5), 32, 'ar')
    ov64 = c.mux(sh6, [c.NOR(cmpk(c, u64, 64, 'eq', 0), cmpk(c, u64, 64, 'eq', -1)),
                       nz(c, Pw, 64)])
    ov32 = c.mux(sh5, [c.NOR(cmpk(c, u32, 32, 'eq', 0), cmpk(c, u32, 32, 'eq', -1)),
                       nz(c, P32, 32)])
    vf20 = c.AND(c.NOT(Q63), c.mux('dbl', [ov32, ov64]))
    res19 = c.mux(Q63, [left, r19], width=64)
    res20 = c.mux(Q63, [left, r20], width=64)
    limf = c.mux('dbl', [k(64, 64), k(128, 64)], width=64)
    fsh = c.mux(cmpn(c, qmag, limf, 64, 'gt'), [c.bits(qmag, 64, [(0, 7)])[0],
                                                c.bits(limf, 64, [(0, 7)])[0]], width=8)
    cat = W.mux(c, 'dbl', [W.cat(W.of(T32, 32), W.of(P32, 32), W.zero(c, 64)),
                           W.cat(W.of('T', 64), W.of('P', 64))])
    fl_ = W.shl(c, cat, fsh, 8)
    fr_ = W.shr(c, cat, fsh, 8)
    l21 = c.mux('dbl', [ext(c, W.net(c, W.sl(c, fl_, 32, 63)), 32, 64),
                        W.net(c, W.sl(c, fl_, 64, 127))], width=64)
    r21 = c.mux('dbl', [ext(c, W.net(c, W.sl(c, fr_, 0, 31)), 32, 64),
                        W.net(c, W.sl(c, fr_, 0, 63))], width=64)
    res21 = c.mux(Q63, [l21, r21], width=64)
    vlo = W.net(c, W.sl(c, v, 0, 63))
    z64 = k(0, 64)
    cands = [vlo, vlo, res2, vlo, vlo, vlo] + [z64] * 10 + \
        [c.OR('P', 'T', width=64), c.AND('P', 'T', width=64), c.XOR('P', 'T', width=64),
         res19, res20, res21] + [z64] * 10
    res0 = c.mux(op, cands, width=64, selw=5)
    lo32 = c.bits(res0, 64, [(0, 31)])[0]
    res = c.mux('dbl', [ext(c, lo32, 32, 64), res0], width=64)
    c.mux('dbl', [c.join([lo32, lo32], [32, 32]), res], out='w', width=64)
    r63, r31 = c.bits(res, 64, [(63, 63), (31, 31)])
    ok = c.OR(cmpk(c, op, 5, 'lt', 6), c.AND(cmpk(c, op, 5, 'gt', 15), cmpk(c, op, 5, 'lt', 22)))
    rz = cmpk(c, res, 64, 'eq', 0)
    Sz = W.eq(c, S, W.zero(c, 68))
    f6 = c.AND(ok, c.mux('dbl', [r31, r63]))
    f5 = c.mux(dec[3], [c.AND(ok, rz), Sz])
    f4 = c.AND(dec[3], c.NOT(S67), c.NOT(Sz))
    f3 = c.OR(c.AND(dec[3], S67), c.AND(c.OR(dec[4], dec[5]), c.NOT(takep)))
    f2 = c.OR(c.AND(c.OR(dec[0], dec[1], dec[3]), vf_v), c.AND(dec[2], ovf2),
              c.AND(dec[20], vf20))
    f0 = c.AND(c.OR(dec[1], dec[3]), cf)
    c.join([f0, K(c, 0), f2, f3, f4, f5, f6], [1] * 7, out='fl')
    return c


# --------------------------------------------------------------- operation
def operation(p, adder_c, int_round_c):
    c = p.circuit('am29327_operation', 'operation')
    c.input('I', 14), c.input('rm', 3), c.input('sdf'), c.input('fmt', 2), c.input('alt', 2)
    c.input('M4'), c.input('M5')
    for x in 'pqt':
        c.input(x + 'c', 3), c.input(x + 's'), c.input(x + 'e', 14)
        if x != 'q':
            c.input(x + 'm', 56)
        c.input(x + 'sn'), c.input(x + 'nf', 52), c.input(x + 'ow', 64), c.input(x + 'dbl')
    c.input('qtexp', 14), c.input('pibme', 7), c.input('tibme', 7)
    c.input('prod_lo', 64), c.input('prod_hi', 48), c.input('iw', 64), c.input('ifl', 7)
    for n, w in (('fin', 1), ('fw', 64), ('ffl', 7), ('spec', 1), ('sw', 64), ('vs', 1),
                 ('vE', 14), ('vF_lo', 64), ('vF_hi', 64), ('vz', 1), ('vzs', 1), ('vze', 7),
                 ('vze_ok', 1), ('fx', 1), ('fv', 1), ('fr', 1), ('fi', 1), ('cmp', 4),
                 ('W', 1), ('rfmt', 2)):
        c.output(n, w)
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    op, isint, sq, st, sp = c.bits('I', 14, [(0, 4), (5, 5), (10, 11), (8, 9), (12, 13)])
    dbl = c.NOT('sdf', out='dbl')
    ops = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 24, 31)
    o = {i: cmpk(c, op, 5, 'eq', i) for i in ops}
    cls = {}
    for x in 'pqt':
        cls[x] = {v: c.tmp('%sc%d' % (x, v)) for v in (0, 2, 3, 4)}
        c.add('Decoder', [('select', 3)], sel=x + 'c',
              **{'out%d' % v: cls[x][v] for v in (0, 2, 3, 4)})
    pc0, pc2, pc3, pc4 = (cls['p'][v] for v in (0, 2, 3, 4))
    qc0, qc2, qc3, qc4 = (cls['q'][v] for v in (0, 2, 3, 4))
    tc0, tc2, tc3, tc4 = (cls['t'][v] for v in (0, 2, 3, 4))

    def gsign(s, code, c4):
        return c.mux(c4, [c.mux(code, [s, c.NOT(s), k(0), k(1)]), s])
    gp, gq, gt = gsign('ps', sp, pc4), gsign('qs', sq, qc4), gsign('ts', st, tc4)
    # result words
    defnan = c.mux(dbl, [k(0x7FC00000, 64), k(0x7FF8000000000000, 64)], width=64)
    resv = c.mux(dbl, [k(0x80000000, 64), k(1 << 63, 64)], width=64)

    def infw(s):
        return c.mux(dbl, [c.join([k(0x7F800000, 31), s, k(0, 32)], [31, 1, 32]),
                           c.join([k(0x7FF0000000000000, 63), s], [63, 1])], width=64)

    def bigw(s):
        return c.mux(dbl, [c.join([k(-1, 31), s, k(0, 32)], [31, 1, 32]),
                           c.join([k(-1, 63), s], [63, 1])], width=64)

    def zw(s):
        return c.mux(dbl, [c.join([k(0, 31), s, k(0, 32)], [31, 1, 32]),
                           c.join([k(0, 63), s], [63, 1])], width=64)

    def nanw(s, f):
        f29 = c.bits(f, 52, [(29, 50)])[0]
        return c.mux(dbl, [c.join([f29, k(1), k(0xFF, 8), s, k(0, 32)], [22, 1, 8, 1, 32]),
                           c.join([c.bits(f, 52, [(0, 50)])[0], k(1), k(0x7FF, 11), s],
                                  [51, 1, 11, 1])], width=64)
    # product and the adder
    prod = W.cat(W.of('prod_lo', 64), W.of('prod_hi', 48))
    p111 = W.bit(c, prod, 111)
    psig = W.mux(c, p111, [W.cat(W.zero(c, 1), W.sl(c, prod, 0, 110)), prod])
    pqe = add(c, add(c, 'pe', 'qe', 14), k(0, 14), 14, cin=p111)
    pz = c.OR(pc0, qc0)
    pqs = c.XOR(gp, gq)
    mac = o[8]
    pm56 = W.cat(W.zero(c, 56), W.of('pm', 56))
    am = W.mux(c, mac, [pm56, psig])
    (am_lo, _), (am_hi, _) = W.words(c, am)
    as_ = {n: c.tmp('as_' + n) for n in ('s', 'E', 'F_lo', 'F_hi', 'z')}
    c.sub(adder_c, **{'as': c.mux(mac, [gp, pqs])}, ae=c.mux(mac, ['pe', pqe], width=14),
          am_lo=am_lo, am_hi=am_hi, az=c.mux(mac, [pc0, pz]), bs=gt, be='te',
          bm_lo=c.join([k(0, 56), c.bits('tm', 56, [(0, 7)])[0]], [56, 8]),
          bm_hi=c.bits('tm', 56, [(8, 55)])[0], bz=tc0, s=as_['s'], E=as_['E'],
          F_lo=as_['F_lo'], F_hi=as_['F_hi'], z=as_['z'])
    # integer rounding of T (ops 6, 7, 9)
    qibm = cmpk(c, 'fmt', 2, 'eq', 3)
    kq = c.mux(qibm, ['qtexp', c.join([k(0, 2), c.bits('qtexp', 14, [(0, 11)])[0]], [2, 12])],
               width=14)
    ie = add(c, 'te', c.mux(o[7], [k(0, 14), kq], width=14), 14)
    im_lo, im_hi, iinex, ibig = (c.tmp(n) for n in ('im_lo', 'im_hi', 'iinex', 'ibig'))
    c.sub(int_round_c, s='ts', E=ie, sig='tm', rm='rm', m_lo=im_lo, m_hi=im_hi,
          inexact=iinex, big=ibig)
    # compare keys
    def key(cc0, cc2, e, m):
        hi = c.mux(cc2, [c.join([c.XOR(e, k(0x2000, 14), width=14), k(0)], [14, 1]),
                         k(1 << 14, 15)], width=15)
        hi = c.mux(cc0, [hi, k(0, 15)], width=15)
        lo = c.mux(c.OR(cc0, cc2), [m, k(0, 56)], width=56)
        return hi, lo
    kph, kpl = key(pc0, pc2, 'pe', 'pm')
    kth, ktl = key(tc0, tc2, 'te', 'tm')
    hg, he_, hl = (c.tmp(n) for n in ('hg', 'he', 'hl'))
    c.add('Comparator', [('width', 15), ('mode', 'unsigned')], a=kph, b=kth, gt=hg, eq=he_, lt=hl)
    lg, le_, ll = (c.tmp(n) for n in ('lg', 'le', 'll'))
    c.add('Comparator', [('width', 56), ('mode', 'unsigned')], a=kpl, b=ktl, gt=lg, eq=le_, lt=ll)
    kp_gt = c.OR(hg, c.AND(he_, lg))
    kp_lt = c.OR(hl, c.AND(he_, ll))
    keq = c.AND(he_, le_)
    bothz = c.AND(cmpk(c, kph, 15, 'eq', 0), cmpk(c, kpl, 56, 'eq', 0),
                  cmpk(c, kth, 15, 'eq', 0), cmpk(c, ktl, 56, 'eq', 0))
    nT = c.NOT(gt)
    ge = c.expr('%s | ~%s & %s | ~%s & ~%s & ~%s | %s & %s & ~%s'
                % (bothz, gp, nT, gp, nT, kp_lt, gp, nT, kp_gt), out='ge')
    eqv = c.OR(bothz, c.AND(c.XNOR(gp, nT), keq))
    # NAN / reserved operands
    usedP = c.OR(o[0], o[1], o[2], o[3], o[4], o[5], o[8], o[10])
    usedQ = c.OR(o[2], o[8])
    usedT = c.OR(o[1], o[3], o[4], o[5], o[8], o[9])
    gpx = c.mux(o[10], [gp, 'ps'])
    gtx = c.mux(o[9], [gt, 'ts'])

    def same(d):
        return c.XNOR(d, dbl)
    sel0 = [(c.AND(usedP, pc3), nanw(gpx, 'pnf')),
            (c.AND(usedP, pc4), c.mux(same('pdbl'), [resv, 'pow'], width=64)),
            (c.AND(usedQ, qc3), nanw(gq, 'qnf')),
            (c.AND(usedQ, qc4), c.mux(same('qdbl'), [resv, 'qow'], width=64)),
            (c.AND(usedT, tc3), nanw(gtx, 'tnf')),
            (c.AND(usedT, tc4), c.mux(same('tdbl'), [resv, 'tow'], width=64))]
    spec0 = c.OR(*[s for s, _ in sel0])
    sw0 = chain(c, sel0, k(0, 64), 64)
    fi0 = c.OR(c.AND(usedP, pc3, 'psn'), c.AND(usedQ, qc3, 'qsn'), c.AND(usedT, tc3, 'tsn'))
    ns0 = c.NOT(spec0)
    # per-case special results (when no NAN / reserved operand came first)
    inv13 = c.AND(pc2, tc2, c.OR(c.XOR(gp, gt), c.NOT('M5')))
    pqinf = c.OR(pc2, qc2)
    inv28a = c.AND(pqinf, pz)
    inv8 = c.AND(pqinf, tc2, c.OR(c.XOR(pqs, gt), c.NOT('M5')))
    sel45 = c.mux(ge, [tc2, pc2])
    sgn4 = c.mux(ge, [c.NOT(gt), gp])
    sgn5 = c.mux(ge, [gt, c.NOT(gp)])
    sgn45 = c.mux(o[5], [sgn4, sgn5])
    rfmt = c.mux(o[11], ['fmt', 'alt'], out='rfmt', width=2)
    rf0, rf3 = cmpk(c, rfmt, 2, 'eq', 0), cmpk(c, rfmt, 2, 'eq', 3)
    rf12 = c.NOR(rf0, rf3)
    tnan = c.OR(tc3, tc4)
    o1112 = c.OR(o[11], o[12])
    fmt0, fmt3 = cmpk(c, 'fmt', 2, 'eq', 0), qibm
    # spec, sw, fi, fr, fx, fv for the floating-point cases
    spec_cases = [
        (o[0], c.OR(spec0, pc2), c.mux(spec0, [infw(gp), sw0], width=64)),
        (c.OR(o[1], o[3]), c.OR(spec0, pc2, tc2),
         c.mux(spec0, [c.mux(inv13, [infw(c.mux(pc2, [gt, gp])), defnan], width=64), sw0],
               width=64)),
        (o[2], c.OR(spec0, pqinf),
         c.mux(spec0, [c.mux(inv28a, [infw(pqs), defnan], width=64), sw0], width=64)),
        (o[8], c.OR(spec0, pqinf, tc2),
         c.mux(spec0, [c.mux(c.OR(inv28a, inv8), [infw(c.mux(pqinf, [gt, pqs])), defnan],
                             width=64), sw0], width=64)),
        (c.OR(o[4], o[5]), c.OR(spec0, sel45),
         c.mux(spec0, [infw(sgn45), sw0], width=64)),
        (o[9], c.OR(spec0, tc2), c.mux(spec0, [infw('ts'), sw0], width=64)),
        (o[10], c.OR(spec0, pc0, pc2),
         c.mux(spec0, [c.mux(pc0, [zw('ps'), chain(c, [(fmt0, infw('ps')), (fmt3, bigw('ps'))],
                                                       resv, 64)], width=64), sw0], width=64)),
        (o1112, c.OR(tnan, tc2),
         c.mux(tnan, [c.mux(rf0, [c.mux(c.OR('M4', rf3), [resv, bigw('ts')], width=64),
                                  infw('ts')], width=64),
                      chain(c, [(c.AND(rf0, tc3), nanw('ts', 'tnf')), (c.AND(rf12, tc4), resv)],
                            chain(c, [(rf0, defnan), (rf3, bigw(k(0)))], resv, 64), 64)],
               width=64))]
    fp = c.AND(c.NOT(isint), cmpk(c, op, 5, 'lt', 13))
    spec = c.AND(fp, c.OR(*[c.AND(cnd, s) for cnd, s, _ in spec_cases]))
    buf(c, spec, 'spec')
    c.add('Buffer', [('width', 64)], out='sw',
          **{'in': chain(c, [(cnd, w) for cnd, _, w in spec_cases], k(0, 64), 64)})
    i2f = c.AND(isint, c.OR(o[6], o[7]))
    tc1 = c.NOR(tc0, tc2, tc3, tc4)
    te55 = c.NOT(cmpk(c, 'te', 14, 'lt', 55, True))
    rnd9 = c.AND(o[9], tc1, c.NOT(te55))
    # fp -> int (ops 6, 7): their own word and flags
    ovf_lim_s = c.OR(im_hi, nz(c, c.bits(im_lo, 64, [(32, 63)])[0], 32),
                     c.AND(c.bits(im_lo, 64, [(31, 31)])[0],
                           nz(c, c.bits(im_lo, 64, [(0, 30)])[0], 31)))
    ovf_lim_d = c.OR(im_hi, c.AND(c.bits(im_lo, 64, [(63, 63)])[0],
                                  nz(c, c.bits(im_lo, 64, [(0, 62)])[0], 63)))
    ovf_pos_s = c.OR(im_hi, nz(c, c.bits(im_lo, 64, [(31, 63)])[0], 33))
    ovf_pos_d = c.OR(im_hi, c.bits(im_lo, 64, [(63, 63)])[0])
    iovf = c.OR(ibig, c.mux('ts', [c.mux(dbl, [ovf_pos_s, ovf_pos_d]),
                                    c.mux(dbl, [ovf_lim_s, ovf_lim_d])]))
    maxpos = c.mux(dbl, [k(0x7FFFFFFF, 64), k(M64 >> 1, 64)], width=64)
    minneg = c.mux(dbl, [k(0x80000000, 64), k(1 << 63, 64)], width=64)
    tbig = c.OR(tc2, tc3, tc4)
    tw0 = chain(c, [(tbig, c.mux(c.AND(tc2, c.NOT('ts')), [minneg, maxpos], width=64)),
                    (c.AND(tc1, iovf), c.mux('ts', [maxpos, minneg], width=64)),
                    (tc1, c.mux('ts', [im_lo, add(c, k(0, 64), im_lo, 64, sub=True)], width=64))],
                k(0, 64), 64)
    tw32 = c.bits(tw0, 64, [(0, 31)])[0]
    tw = c.mux(dbl, [ext(c, tw32, 32, 64), tw0], width=64)
    fw67 = c.mux(dbl, [c.join([tw32, tw32], [32, 32]), tw], width=64)
    fx67 = c.AND(tc1, c.NOT(iovf), iinex)
    fv67 = c.OR(tc2, c.AND(tc1, iovf))
    fr67 = c.AND(tbig, c.NOT(tc2))
    fi67 = c.OR(tbig, c.AND(tc1, iovf))
    nf3 = c.NOT(fmt3)
    ffl67 = c.join([c.AND(nf3, fi67), c.AND(nf3, fr67), fv67, k(0), fx67,
                    cmpk(c, tw, 64, 'eq', 0),
                    c.mux(dbl, [c.bits(tw, 64, [(31, 31)])[0], c.bits(tw, 64, [(63, 63)])[0]])],
                   [1] * 7)
    # final word cases
    pow32 = c.bits('pow', 64, [(0, 31)])[0]
    movew = c.mux('pdbl', [c.join([pow32, pow32], [32, 32]), 'pow'], width=64)
    bint = c.AND(isint, c.NOR(o[6], o[7], o[24], o[31]))
    fp67 = c.AND(fp, c.OR(o[6], o[7]))
    c.OR(o[24], o[31], bint, fp67, c.AND(c.NOT(isint), cmpk(c, op, 5, 'gt', 12)), out='fin')
    c.add('Buffer', [('width', 64)], out='fw', **{'in': chain(
        c, [(o[24], movew), (o[31], k(0, 64)), (bint, 'iw'), (fp67, fw67)], k(0, 64), 64)})
    c.add('Buffer', [('width', 7)], out='ffl', **{'in': chain(
        c, [(o[24], c.join([k(0, 6), c.bits(movew, 64, [(63, 63)])[0]], [6, 1])),
            (o[31], k(0, 7)), (bint, 'ifl'), (fp67, ffl67)], k(0, 7), 7)})
    # flags found here (used when the word is not final)
    fi_fp = c.OR(c.AND(spec0, fi0),
                 c.AND(ns0, c.OR(c.AND(c.OR(o[1], o[3]), inv13),
                                 c.AND(c.OR(o[2], o[8]), c.OR(inv28a, c.AND(o[8], inv8))),
                                 c.AND(o[10], pc0))),
                 c.AND(o1112, tnan, c.NOT(c.AND(rf0, tc3)), c.NOT(c.AND(rf12, tc4))),
                 c.AND(o1112, rf0, tc3, 'tsn'))
    fr_fp = c.OR(spec0,
                 c.AND(ns0, c.OR(c.AND(c.OR(o[1], o[3]), inv13),
                                 c.AND(c.OR(o[2], o[8]), c.OR(inv28a, c.AND(o[8], inv8))),
                                 c.AND(o[10], pc0, c.NOT(fmt0), c.NOT(fmt3)))),
                 c.AND(o1112, tnan),
                 c.AND(o1112, tc2, c.NOT(rf0), c.NOT('M4'), c.NOT(rf3)))
    fxv = c.AND(o1112, tc2, c.NOT(rf0))
    c.AND(fp, fi_fp, out='fi')
    c.AND(fp, fr_fp, out='fr')
    c.OR(c.AND(fp, fxv), c.AND(fp, ns0, rnd9, iinex), out='fx')
    c.AND(fp, fxv, out='fv')
    c.join([k(0), c.NOT(ge), c.AND(ge, c.NOT(eqv)), eqv], [1] * 4, out='cmp_v')
    c.mux(c.AND(o[3], c.NOR(pc3, pc4, tc3, tc4)), [c.mux(o[3], [k(0, 4), k(1, 4)], width=4),
                                                    'cmp_v'], out='cmp', width=4)
    c.AND(c.OR(o[4], o[5]), ns0, c.NOT(ge), out='W')
    # the exact value for rounding
    tow63, tow31, tow32 = c.bits('tow', 64, [(63, 63), (31, 31), (0, 31)])
    mag_d = c.mux(tow63, ['tow', add(c, k(0, 64), 'tow', 64, sub=True)], width=64)
    mag_s = ext(c, c.mux(tow31, [tow32, add(c, k(0, 32), tow32, 32, sub=True)], width=32), 32, 64)
    mag = c.mux('tdbl', [mag_s, mag_d], width=64)
    lzi = c.NOT(W.high1(c, mag, 64, present=False), width=6)       # 63 - index
    e_i2f = add(c, add(c, k(63, 14), ext(c, lzi, 6, 14), 14, sub=True),
                c.mux(o[7], [k(0, 14), kq], width=14), 14)
    lzm = c.NOT(W.high1(c, im_lo, 64, present=False), width=6)
    # value sources: 0 P, 1 T, 2 sum, 3 product, 4 integer, 5 rounded T, 6 seed
    src = chain(c, [(i2f, k(4, 3)), (o[0], k(0, 3)), (c.OR(o[1], o[3], o[8]), k(2, 3)),
                    (o[2], k(3, 3)), (c.OR(o[4], o[5]), c.mux(ge, [k(1, 3), k(0, 3)], width=3)),
                    (o[9], c.mux(te55, [k(5, 3), k(1, 3)], width=3)), (o[10], k(6, 3))],
                k(1, 3), 3)
    nE = add(c, add(c, k(0, 14), 'pe', 14, sub=True), k(1, 14), 14, sub=True)
    c.mux(src, ['pe', 'te', as_['E'], pqe, e_i2f,
                add(c, k(63, 14), ext(c, lzm, 6, 14), 14, sub=True), nE], out='vE', width=14,
          selw=3)
    psig16 = W.cat(W.zero(c, 16), psig)
    (ps_lo, _), (ps_hi, _) = W.words(c, psig16)
    z64 = k(0, 64)
    c.mux(src, [c.join([k(0, 8), 'pm'], [8, 56]), c.join([k(0, 8), 'tm'], [8, 56]),
                as_['F_hi'], ps_hi, shift(c, mag, lzi, 64, 'll'),
                shift(c, im_lo, lzm, 64, 'll'), k(3 << 62, 64)], out='vF_hi', width=64, selw=3)
    c.mux(src, [z64, z64, as_['F_lo'], ps_lo, z64, z64, z64], out='vF_lo', width=64, selw=3)
    vz_src = c.mux(src, [pc0, tc0, as_['z'], pz, cmpk(c, mag, 64, 'eq', 0),
                         cmpk(c, im_lo, 64, 'eq', 0), k(0)], selw=3)
    c.OR(vz_src, c.AND(o[9], tc0), out='vz')
    rm1 = cmpk(c, 'rm', 3, 'eq', 1)
    vs = chain(c, [(i2f, c.mux('tdbl', [tow31, tow63])), (o[0], gp),
                   (c.OR(o[1], o[3], o[8]), as_['s']), (o[2], pqs), (c.OR(o[4], o[5]), sgn45),
                   (c.OR(o[9], o1112), 'ts'), (o[10], 'ps')], k(0), 1)
    buf(c, vs, 'vs')
    vzs13 = c.mux(c.AND(pc0, tc0, c.XNOR(gp, gt)), [rm1, gp])
    vzs8 = c.mux(c.AND(pz, tc0, c.XNOR(pqs, gt)), [rm1, pqs])
    buf(c, chain(c, [(i2f, k(0)), (c.OR(o[1], o[3]), vzs13), (o[8], vzs8)], vs, 1), 'vzs')
    c.mux(cmpn(c, 'pibme', 'tibme', 7, 'gt'), ['tibme', 'pibme'], out='vze', width=7)
    c.AND(fp, c.OR(o[1], o[3]), fmt3, out='vze_ok')
    return c


# ------------------------------------------------------------ renormalize
CASES = [  # (fmt, dbl): p, fb, eb, bias, emin, emax
    (24, 23, 8, 127, -126, 127), (53, 52, 11, 1023, -1022, 1023),
    (24, 23, 8, 129, -128, 126), (56, 55, 8, 129, -128, 126),
    (24, 23, 8, 129, -128, 126), (53, 52, 11, 1025, -1024, 1022),
    (24, 24, 7, 64, 0, 0), (56, 56, 7, 64, 0, 0)]


def renormalize(p):
    c = p.circuit('am29327_renormalize', 'renormalize')
    c.input('s'), c.input('E', 14), c.input('F_lo', 64), c.input('F_hi', 64), c.input('z')
    c.input('zs'), c.input('ze', 7), c.input('ze_ok'), c.input('fmt', 2), c.input('dbl')
    c.input('rm', 3)
    for m in (4, 6, 7, 8, 9):
        c.input('M%d' % m)
    c.output('r', 64), c.output('fx'), c.output('fu'), c.output('fv'), c.output('fr')
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    fd = c.join(['dbl', 'fmt'], [1, 2])

    def tab(f, w):
        vals = [f(*cs, fmt=i >> 1) for i, cs in enumerate(CASES)]
        if len(set(vals)) == 1:
            return k(vals[0], w)
        return c.mux(fd, [k(v, w) for v in vals], width=w)
    P = tab(lambda p_, fb, eb, b, lo, hi, fmt: p_, 6)
    fb = tab(lambda p_, fb, eb, b, lo, hi, fmt: fb, 6)
    bias = tab(lambda p_, fb, eb, b, lo, hi, fmt: b, 14)
    emin = tab(lambda p_, fb, eb, b, lo, hi, fmt: lo, 14)
    emax = tab(lambda p_, fb, eb, b, lo, hi, fmt: hi, 14)
    emask = tab(lambda p_, fb, eb, b, lo, hi, fmt: (1 << eb) - 1, 64)
    fmask = tab(lambda p_, fb, eb, b, lo, hi, fmt: (1 << fb) - 1, 64)
    largest = tab(lambda p_, fb, eb, b, lo, hi, fmt:
                  (((1 << eb) - 1 - (fmt == 0)) << fb) | ((1 << fb) - 1), 64)
    infb = tab(lambda p_, fb, eb, b, lo, hi, fmt: ((1 << eb) - 1) << fb, 64)
    half = tab(lambda p_, fb, eb, b, lo, hi, fmt: 1 << (p_ - 1), 64)
    ibm_half = tab(lambda p_, fb, eb, b, lo, hi, fmt: 1 << max(fb - 4, 0), 64)
    ieee = cmpk(c, 'fmt', 2, 'eq', 0)
    ibm = cmpk(c, 'fmt', 2, 'eq', 3)
    trap = c.AND(ieee, 'M6')

    def sbit_of(s):
        return c.mux('dbl', [c.join([k(0, 31), s, k(0, 32)], [31, 1, 32]),
                             c.join([k(0, 63), s], [63, 1])], width=64)
    sbit = sbit_of('s')
    wrapb = c.mux('dbl', [k(192, 14), k(1536, 14)], width=14)
    flo_nz = nz(c, 'F_lo', 64)
    # normal rounding
    kept, g, st = top_round(c, 'F_hi', flo_nz, P)
    inex = c.OR(g, st)
    mr = add(c, kept, k(0, 64), 64, cin=up(c, 'rm', 's', c.bits(kept, 64, [(0, 0)])[0], g, st))
    carry = c.bits(shift(c, mr, P, 64, 'lr'), 64, [(0, 0)])[0]
    xr = add(c, 'E', k(0, 14), 14, cin=carry)
    mant = c.mux(carry, [mr, half], width=64)
    # denormalized result: {F, 128'b0} >> (emin - E)
    d2 = add(c, ext(c, emin, 14, 15, c.bits(emin, 14, [(13, 13)])[0]),
             ext(c, 'E', 14, 15, c.bits('E', 14, [(13, 13)])[0]), 15, sub=True)
    sh2 = c.mux(cmpk(c, d2, 15, 'gt', 255, True), [c.bits(d2, 15, [(0, 7)])[0], k(255, 8)],
                width=8)
    e2 = W.shr(c, W.cat(W.zero(c, 128), W.of('F_lo', 64), W.of('F_hi', 64)), sh2, 8)
    kept2, g2, st2 = top_round(c, W.net(c, W.sl(c, e2, 192, 255)), W.nz(c, W.sl(c, e2, 0, 191)), P)
    inex2 = c.OR(g2, st2)
    rd = add(c, kept2, k(0, 64), 64, cin=up(c, 'rm', 's', c.bits(kept2, 64, [(0, 0)])[0], g2, st2))
    # IBM: hexadecimal exponent, {F, 3'b0} >> (3 - E[1:0])
    e10 = c.bits('E', 14, [(0, 1)])[0]
    n3 = add(c, add(c, fb, k(3, 6), 6, sub=True), ext(c, e10, 2, 6), 6)
    kept3, g3, st3 = top_round(c, 'F_hi', flo_nz, n3)
    mr3 = add(c, kept3, k(0, 64), 64, cin=up(c, 'rm', 's', c.bits(kept3, 64, [(0, 0)])[0], g3, st3))
    carry3 = c.bits(shift(c, mr3, fb, 64, 'lr'), 64, [(0, 0)])[0]
    mant3 = c.mux(carry3, [mr3, ibm_half], width=64)
    E13 = c.bits('E', 14, [(13, 13)])[0]
    kk = add(c, c.join([c.bits('E', 14, [(2, 13)])[0], E13, E13], [12, 1, 1]), k(1, 14), 14)
    be = add(c, add(c, kk, k(64, 14), 14), k(0, 14), 14, cin=carry3)
    fx3 = c.OR(g3, st3)
    b_hi = cmpk(c, be, 14, 'gt', 127, True)
    b_lo = cmpk(c, be, 14, 'lt', 0, True)
    pack3 = c.OR(sbit, shift(c, ext(c, c.bits(be, 14, [(0, 6)])[0], 7, 64), fb, 64, 'll'), mant3,
                 width=64)
    # cases
    ov = cmpn(c, xr, emax, 14, 'gt', True)
    un = cmpn(c, xr, emin, 14, 'lt', True)
    ef = chain(c, [(ov, add(c, add(c, xr, wrapb, 14, sub=True), bias, 14)),
                   (un, add(c, add(c, xr, wrapb, 14), bias, 14))], add(c, xr, bias, 14), 14)
    pack = c.OR(sbit, shift(c, c.AND(ext(c, ef, 14, 64), emask, width=64), fb, 64, 'll'),
                c.AND(mant, fmask, width=64), width=64)
    rm3 = cmpk(c, 'rm', 3, 'eq', 3)
    rm1, rm2 = cmpk(c, 'rm', 3, 'eq', 1), cmpk(c, 'rm', 3, 'eq', 2)
    bigsel = c.expr('M4 | %s & (%s | %s & ~s | %s & s)' % (ieee, rm3, rm1, rm2))
    resvw = c.mux('dbl', [k(0x80000000, 64), k(1 << 63, 64)], width=64)
    r_ov = c.mux(trap, [chain(c, [(bigsel, c.OR(sbit, largest, width=64)),
                                  (ieee, c.OR(sbit, infb, width=64))], resvw, 64), pack],
                 width=64)
    r_un = chain(c, [(c.NOT(ieee), k(0, 64)), (trap, pack), ('M7', sbit)],
                 c.OR(sbit, rd, width=64), 64)
    r_ibm = chain(c, [(b_hi, c.mux('M4', [pack3, c.OR(sbit, largest, width=64)], width=64)),
                      (b_lo, c.mux('M9', [k(0, 64), pack3], width=64))], pack3, 64)
    zeb = shift(c, ext(c, 'ze', 7, 64), fb, 64, 'll')
    r_z = chain(c, [(ieee, sbit_of('zs')), (c.AND(ibm, 'ze_ok', 'M8'), zeb)], k(0, 64), 64)
    c.add('Buffer', [('width', 64)], out='r', **{'in': chain(
        c, [('z', r_z), (ibm, r_ibm), (ov, r_ov), (un, r_un)], pack, 64)})
    nzb = c.NOT('z')
    ni = c.AND(nzb, c.NOT(ibm))
    fx_i = c.OR(fx3, c.AND(b_hi, 'M4'), c.AND(b_lo, c.NOT(b_hi), c.NOT('M9')))
    fx_n = chain(c, [(ov, c.mux(trap, [k(1), inex])),
                     (un, chain(c, [(c.NOT(ieee), k(1)), (trap, inex), ('M7', k(1))], inex2, 1))],
                 inex, 1)
    c.OR(c.AND(nzb, ibm, fx_i), c.AND(ni, fx_n), out='fx')
    fu_n = c.AND(c.NOT(ov), un, c.OR(c.NOT(ieee), trap, 'M7', inex2))
    c.OR(c.AND(nzb, ibm, b_lo, c.NOT(b_hi)), c.AND(ni, fu_n), out='fu')
    c.OR(c.AND(nzb, ibm, b_hi), c.AND(ni, ov), out='fv')
    c.AND(ni, ov, c.NOT(trap), c.NOT(bigsel), c.NOT(ieee), out='fr')
    return c


# ----------------------------------------------------------------- result
ROWS = {}
for f_, ops_, row_ in [
        (0, (0, 1, 2, 11, 12), 0b11111), (0, (8, 10), 0b01111), (0, (9,), 0b10111),
        (1, (0,), 0b10110), (2, (0,), 0b11110), (1, (1, 2), 0b11110), (2, (1, 2), 0b11110),
        (1, (8,), 0b01110), (2, (8,), 0b01110), (1, (9,), 0b10110), (2, (9,), 0b10110),
        (1, (10,), 0b01111), (2, (10,), 0b01111), (1, (11, 12), 0b11111),
        (2, (11, 12), 0b11111), (3, (12,), 0b11111), (3, (0, 9), 0b10100),
        (3, (1, 2), 0b11100), (3, (8,), 0b01100), (3, (10,), 0b00101), (3, (11,), 0b11110)]:
    for o_ in ops_:
        ROWS[(f_ << 4) | o_] = row_


def result(p):
    c = p.circuit('am29327_result', 'result')
    for n, w in (('fin', 1), ('fw', 64), ('ffl', 7), ('spec', 1), ('sw', 64), ('pr', 64),
                 ('pfx', 1), ('pfu', 1), ('pfv', 1), ('pfr', 1), ('fx', 1), ('fv', 1),
                 ('fr', 1), ('fi', 1), ('cmp', 4), ('W', 1), ('op', 5), ('isint', 1),
                 ('fmt', 2), ('rfmt', 2), ('dbl', 1), ('sf', 2), ('sq', 2), ('sgnP', 1),
                 ('sgnT', 1)):
        c.input(n, w)
    c.output('Y', 64), c.output('fl', 7)
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    r = c.mux('spec', ['pr', 'sw'], width=64)
    ns_ = c.NOT('spec')
    mm = c.AND(c.NOT('isint'), c.OR(cmpk(c, 'op', 5, 'eq', 4), cmpk(c, 'op', 5, 'eq', 5)))
    x = c.mux(mm, [c.OR('fx', c.AND(ns_, 'pfx')), 'fx'])
    u = c.AND(c.NOT(mm), ns_, 'pfu')
    v = c.mux(mm, [c.OR('fv', c.AND(ns_, 'pfv')), 'fv'])
    rr = c.mux(mm, [c.OR('fr', c.AND(ns_, 'pfr')), 'fr'])
    r63, r62, r31, r30, e8d, e11d, e8s, m56, m24 = c.bits(r, 64, [
        (63, 63), (0, 62), (31, 31), (0, 30), (55, 62), (52, 62), (23, 30), (0, 55), (0, 23)])
    s0 = c.mux('dbl', [r31, r63])
    sq1, sq0 = c.bits('sq', 2, [(1, 1), (0, 0)])
    op045 = c.OR(cmpk(c, 'op', 5, 'eq', 0), cmpk(c, 'op', 5, 'eq', 4), cmpk(c, 'op', 5, 'eq', 5))
    ns = c.mux(c.AND(op045, sq1), [c.mux('sf', [s0, c.NOT(s0), k(0), k(1)]),
                                   c.mux(sq0, ['sgnP', 'sgnT'])])
    zmag0 = c.mux('dbl', [cmpk(c, r30, 31, 'eq', 0), cmpk(c, r62, 63, 'eq', 0)])
    zmag3 = c.mux('dbl', [cmpk(c, m24, 24, 'eq', 0), cmpk(c, m56, 56, 'eq', 0)])
    ez8s = cmpk(c, e8s, 8, 'eq', 0)
    ez1 = c.mux('dbl', [ez8s, cmpk(c, e8d, 8, 'eq', 0)])
    ez2 = c.mux('dbl', [ez8s, cmpk(c, e11d, 11, 'eq', 0)])
    ez = c.mux('rfmt', [k(0), ez1, ez2, k(0)])
    zero = c.mux('rfmt', [zmag0, c.AND(ez1, c.NOT(s0)), c.AND(ez2, c.NOT(s0)), zmag3])
    resv = c.AND(ez, s0)
    chg = c.AND(c.NOT('isint'), c.NOT(resv),
                c.NOT(c.AND(c.NOT(cmpk(c, 'rfmt', 2, 'eq', 0)), zero)))
    s2 = c.mux(chg, [s0, ns])
    r2 = c.mux('dbl', [c.join([r30, s2, c.bits(r, 64, [(32, 63)])[0]], [31, 1, 32]),
                       c.join([r62, s2], [63, 1])], width=64)
    zero2 = c.mux(c.OR(cmpk(c, 'rfmt', 2, 'eq', 1), cmpk(c, 'rfmt', 2, 'eq', 2)),
                  [c.mux('rfmt', [zmag0, k(0), k(0), zmag3]), c.AND(ez, c.NOT(s2))])
    r2lo = c.bits(r2, 64, [(0, 31)])[0]
    y = c.mux('dbl', [c.join([r2lo, r2lo], [32, 32]), r2], width=64)
    c.mux('fin', [y, 'fw'], out='Y', width=64)
    op4 = c.bits('op', 5, [(0, 3)])[0]
    row = c.tmp('row')
    c.rom(c.join([op4, 'fmt'], [4, 2]), row, 6, 5, [ROWS.get(a, 0) for a in range(64)],
          label='FLAG_ROWS')
    rb = c.split(row, 5)                                           # fi rr v u x
    nf3 = c.NOT(cmpk(c, 'fmt', 2, 'eq', 3))
    f0 = cmpk(c, 'fmt', 2, 'eq', 0)
    c3, c2, c1, c0 = c.bits('cmp', 4, [(3, 3), (2, 2), (1, 1), (0, 0)])
    is3 = c.AND(c.NOT('isint'), cmpk(c, 'op', 5, 'eq', 3))
    is7 = cmpk(c, 'op', 5, 'eq', 7)
    fl = [None] * 7
    fl[6] = s2
    fl[5] = c.mux(is3, [zero2, c3])
    fl[4] = chain(c, [('isint', x), (is3, c2), (mm, k(0))], c.AND(rb[4], x), 1)
    fl[3] = chain(c, [('isint', c.AND(is7, u)), (is3, c1), (mm, 'W')], c.AND(rb[3], u), 1)
    fl[2] = chain(c, [('isint', c.AND(is7, v)), (is3, c.AND(nf3, c0)), (mm, k(0))],
                  c.AND(rb[2], v), 1)
    fl[1] = chain(c, [('isint', c.AND(is7, rr)), (c.OR(is3, mm), c.AND(nf3, rr))],
                  c.AND(rb[1], rr), 1)
    fl[0] = chain(c, [('isint', k(0)), (c.OR(is3, mm), c.AND(f0, 'fi'))],
                  c.AND(rb[0], 'fi'), 1)
    c.mux('fin', [c.join(fl, [1] * 7), 'ffl'], out='fl', width=7)
    return c


# -------------------------------------------------------------------- ALU
def multiplier(p):
    c = p.circuit('am29327_multiplier', 'multiplier')
    c.input('a', 64), c.input('b', 64), c.output('p_lo', 64), c.output('p_hi', 64)
    c.add('Multiplier', [('width', 64)], a='a', b='b', out='p_lo', cout='p_hi')
    return c


UNPACK_OUT = (('cls', 'c', 3), ('sign', 's', 1), ('E', 'e', 14), ('M', 'm', 56),
              ('snan', 'sn', 1), ('nanf', 'nf', 52), ('texp', 'tx', 14), ('ibme', 'ib', 7),
              ('ow', 'ow', 64))


def alu(p):
    c = p.circuit('am29327_alu', 'alu')
    c.input('CLK'), c.input('mode', 21), c.input('I', 14), c.input('RM', 3), c.input('SDF')
    c.input('TSEL', 4), c.input('P', 64), c.input('Q', 64), c.input('T', 64)
    c.input('pdbl'), c.input('qdbl'), c.input('tdbl')
    c.output('tsel_e', 4), c.output('tint_e'), c.output('Y', 64), c.output('Yfl', 7)
    c.output('Ysdf')
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    fmt, alt, M4, M5, M6, M7, M8, M9, M11, M12, M13, M19, M20 = c.bits('mode', 21, [
        (0, 1), (2, 3), (4, 4), (5, 5), (6, 6), (7, 7), (8, 8), (9, 9), (11, 11), (12, 12),
        (13, 13), (19, 19), (20, 20)])
    up_ = unpack(p)
    L = {}
    for x, dn in (('p', 'pdbl'), ('q', 'qdbl')):
        conn = {}
        for port, sfx, w in UNPACK_OUT:
            conn[port] = L[x + sfx] = c.tmp('l' + x + sfx)
        c.sub(up_, w=x.upper(), dbl=dn, fmt=fmt, **conn)

    def val(x, d):
        x63, xhi = c.bits(x, 64, [(63, 63), (32, 63)])
        return c.mux(d, [ext(c, xhi, 32, 64, x63), x], width=64)
    pv, qv, tv = val('P', 'pdbl'), val('Q', 'qdbl'), val('T', 'tdbl')
    idbl = c.NOT('SDF')
    I5 = c.bits('I', 14, [(5, 5)])[0]

    def mag(v):
        v63, v31, v32 = c.bits(v, 64, [(63, 63), (31, 31), (0, 31)])
        neg = c.AND(M11, c.mux(idbl, [v31, v63]))
        md = c.mux(neg, [v, add(c, k(0, 64), v, 64, sub=True)], width=64)
        ms = ext(c, c.mux(neg, [v32, add(c, k(0, 32), v32, 32, sub=True)], width=32), 32, 64)
        return neg, c.mux(idbl, [ms, md], width=64)
    pneg, pmag = mag(pv)
    qneg, qmag = mag(qv)
    lp_lo, lp_hi = c.tmp('lprod_lo'), c.tmp('lprod_hi')
    c.sub(multiplier(p), a=c.mux(I5, [ext(c, L['pm'], 56, 64), pmag], width=64),
          b=c.mux(I5, [ext(c, L['qm'], 56, 64), qmag], width=64), p_lo=lp_lo, p_hi=lp_hi)
    # AB pipeline register (a pipelined multiply-accumulate)
    I50 = c.bits('I', 14, [(0, 5)])[0]

    def reg(d, w, label):
        q = c.tmp(label)
        c.add('Register', [('width', w)], label=label, q=q, d=d, clk='CLK')
        return q
    abv = reg(c.AND(M20, cmpk(c, I50, 6, 'eq', 8)), 1, 'AB_V')
    ab_on = c.AND(abv, M20, out='ab_on')

    def ab(n, w, label):
        return c.mux(ab_on, [n, reg(n, w, label)], width=w)
    eI = ab('I', 14, 'AB_I')
    eRM = ab('RM', 3, 'AB_RM')
    eSDF = ab('SDF', 1, 'AB_SDF')
    c.add('Buffer', [('width', 4)], out='tsel_e', **{'in': ab('TSEL', 4, 'AB_TSEL')})
    eI5, eI40 = c.bits(eI, 14, [(5, 5), (0, 4)])
    buf(c, eI5, 'tint_e')
    E = {}
    for x in 'pq':
        for port, sfx, w in UNPACK_OUT:
            if (x, sfx) in (('p', 'tx'), ('q', 'ib')):
                continue
            E[x + sfx] = ab(L[x + sfx], w, 'AB_%s%s' % (x.upper(), sfx.upper()))
    E['pdbl'] = ab('pdbl', 1, 'AB_PDBL')
    E['qdbl'] = ab('qdbl', 1, 'AB_QDBL')
    pr_lo = ab(lp_lo, 64, 'AB_PROD_LO')
    pr_hi = ab(c.bits(lp_hi, 64, [(0, 47)])[0], 48, 'AB_PROD_HI')
    tfmt = c.mux(c.AND(c.NOT(eI5), cmpk(c, eI40, 5, 'eq', 12)), [fmt, alt], width=2)
    T = {}
    conn = {}
    for port, sfx, w in UNPACK_OUT:
        conn[port] = T['t' + sfx] = c.tmp('t' + sfx)
    c.sub(up_, w='T', dbl='tdbl', fmt=tfmt, **conn)
    iw, ifl = c.tmp('iw'), c.tmp('ifl')
    c.sub(int_unit(p), I='I', rm='RM', dbl=idbl, M11=M11, M12=M12, M13=M13, P=pv, Q=qv, T=tv,
          prod_lo=lp_lo, prod_hi=lp_hi, pneg=c.XOR(pneg, qneg), w=iw, fl=ifl)
    O = {n: c.tmp('o_' + n) for n in ('fin', 'fw', 'ffl', 'spec', 'sw', 'vs', 'vE', 'vF_lo',
                                      'vF_hi', 'vz', 'vzs', 'vze', 'vze_ok', 'fx', 'fv', 'fr',
                                      'fi', 'cmp', 'W', 'rfmt')}
    oconn = dict(I=eI, rm=eRM, sdf=eSDF, fmt=fmt, alt=alt, M4=M4, M5=M5,
                 qtexp=L['qtx'], pibme=E['pib'], tibme=T['tib'], prod_lo=pr_lo, prod_hi=pr_hi,
                 iw=iw, ifl=ifl, tdbl='tdbl', pdbl=E['pdbl'], qdbl=E['qdbl'])
    for x in 'pq':
        for port, sfx in (('c', 'c'), ('s', 's'), ('e', 'e'), ('m', 'm'), ('sn', 'sn'),
                          ('nf', 'nf'), ('ow', 'ow')):
            if (x, port) != ('q', 'm'):
                oconn[x + port] = E[x + sfx]
    for port in ('c', 's', 'e', 'm', 'sn', 'nf', 'ow'):
        oconn['t' + port] = T['t' + port]
    oconn['qtexp'] = E['qtx']
    c.sub(operation(p, adder(p), int_round(p)), **oconn, **O)
    # BC pipeline register (a result before rounding)
    eI76, eI1110 = c.bits(eI, 14, [(6, 7), (10, 11)])
    edbl = c.NOT(eSDF)
    path = [('fin', 1), ('fw', 64), ('ffl', 7), ('spec', 1), ('sw', 64), ('vs', 1),
            ('vE', 14), ('vF_lo', 64), ('vF_hi', 64), ('vz', 1), ('vzs', 1), ('vze', 7),
            ('vze_ok', 1), ('fx', 1), ('fv', 1), ('fr', 1), ('fi', 1), ('cmp', 4), ('W', 1),
            ('rfmt', 2)]
    nets = {n: O[n] for n, _ in path}
    nets.update(op=eI40, int=eI5, dbl=edbl, rm=eRM, sf=eI76, sq=eI1110, sgnP=E['ps'],
                sgnT=T['ts'])
    widths = dict(path, op=5, int=1, dbl=1, rm=3, sf=2, sq=2, sgnP=1, sgnT=1)
    flow = c.OR(c.NOT(M20), c.AND(c.NOT(M19), ab_on))
    C = {n: c.mux(flow, [reg(nets[n], widths[n], 'BC_' + n.upper()), nets[n]], width=widths[n])
         for n in nets}
    pr, pfx, pfu, pfv, pfr = (c.tmp(n) for n in ('pr', 'pfx', 'pfu', 'pfv', 'pfr'))
    c.sub(renormalize(p), s=C['vs'], E=C['vE'], F_lo=C['vF_lo'], F_hi=C['vF_hi'], z=C['vz'],
          zs=C['vzs'], ze=C['vze'], ze_ok=C['vze_ok'], fmt=C['rfmt'], dbl=C['dbl'], rm=C['rm'],
          M4=M4, M6=M6, M7=M7, M8=M8, M9=M9, r=pr, fx=pfx, fu=pfu, fv=pfv, fr=pfr)
    c.sub(result(p), fin=C['fin'], fw=C['fw'], ffl=C['ffl'], spec=C['spec'], sw=C['sw'], pr=pr,
          pfx=pfx, pfu=pfu, pfv=pfv, pfr=pfr, fx=C['fx'], fv=C['fv'], fr=C['fr'], fi=C['fi'],
          cmp=C['cmp'], W=C['W'], op=C['op'], isint=C['int'], fmt=fmt, rfmt=C['rfmt'],
          dbl=C['dbl'], sf=C['sf'], sq=C['sq'], sgnP=C['sgnP'], sgnT=C['sgnT'], Y='Y', fl='Yfl')
    c.NOT(C['dbl'], out='Ysdf')
    return c


# ---------------------------------------------------- registers and muxes
def operand_router(p):
    c = p.circuit('am29327_operand_router', 'operand_router')
    c.input('CLK'), c.input('R', 32), c.input('S', 32), c.input('M14'), c.input('M15')
    c.input('M16'), c.output('r_d', 64), c.output('s_d', 64)
    nM15 = c.NOT('M15')
    for n, d in (('rt_n', 'R'), ('st_n', 'S')):
        c.add('Register', [('width', 32), ('trigger', 'falling')], label=n.upper(), q=n, d=d,
              clk='CLK', en=nM15)
    for n, d in (('rt_p', 'R'), ('st_p', 'S')):
        c.add('Register', [('width', 32)], label=n.upper(), q=n, d=d, clk='CLK', en='M15')
    rt = c.mux('M15', ['rt_n', 'rt_p'], width=32)
    st = c.mux('M15', ['st_n', 'st_p'], width=32)
    RS, TT = c.join(['S', 'R'], [32, 32]), c.join([st, rt], [32, 32])
    sel = c.join(['M14', 'M16'], [1, 1])
    c.mux(sel, [c.join([rt, 'R'], [32, 32]), c.join(['R', rt], [32, 32]), TT, RS], out='r_d',
          width=64)
    c.mux(sel, [c.join([st, 'S'], [32, 32]), c.join(['S', st], [32, 32]), RS, TT], out='s_d',
          width=64)
    return c


def operand_register(p):
    c = p.circuit('am29327_operand_register', 'operand_register')
    c.input('CLK'), c.input('EN_n'), c.input('d', 64), c.input('sd')
    c.output('q', 64), c.output('dbl')
    en = c.NOT('EN_n')
    c.add('Register', [('width', 64)], label='WORD', q='q', d='d', clk='CLK', en=en)
    c.add('Register', [('width', 1)], label='DBL', q='dbl', d=c.NOT('sd'), clk='CLK', en=en)
    return c


def instruction_register(p):
    c = p.circuit('am29327_instruction_register', 'instruction_register')
    c.input('CLK'), c.input('ENI_n')
    fields = (('PSEL', 4), ('QSEL', 4), ('TSEL', 4), ('RM', 3), ('I', 14), ('SDF', 1))
    for n, w in fields:
        c.input(n + '_d', w)
    for n, w in fields:
        c.output(n, w)
    en = c.NOT('ENI_n')
    for n, w in fields:
        c.add('Register', [('width', w)], label='IR_' + n, q=n, d=n + '_d', clk='CLK', en=en)
    return c


def mode_register(p):
    c = p.circuit('am29327_mode_register', 'mode_register')
    c.input('CLK'), c.input('load'), c.input('R', 32), c.output('mode', 21)
    c.add('Register', [('width', 21)], label='MODE', q='mode',
          d=c.bits('R', 32, [(0, 20)])[0], clk='CLK', en='load')
    return c


def register_file(p):
    c = p.circuit('am29327_register_file', 'register_file')
    c.input('CLK'), c.input('ENRF_n'), c.input('RFSEL', 3), c.input('d', 64), c.input('sd')
    for i in range(8):
        c.output('RF%d' % i, 64)
    for i in range(8):
        c.output('RF%d_DBL' % i)
    dec = {i: c.tmp('w%d' % i) for i in range(8)}
    c.add('Decoder', [('select', 3)], sel='RFSEL', **{'out%d' % i: dec[i] for i in range(8)})
    we = c.NOT('ENRF_n')
    dbl = c.NOT('sd')
    for i in range(8):
        en = c.AND(we, dec[i])
        c.add('Register', [('width', 64)], label='RF%d' % i, q='RF%d' % i, d='d', clk='CLK', en=en)
        c.add('Register', [('width', 1)], label='RF%d_D' % i, q='RF%d_DBL' % i, d=dbl,
              clk='CLK', en=en)
    return c


def constants():
    """The operand multiplexer constants, by {isint, fmt, sel[2:0]}."""
    fp = {0: [0x3FE0000000000000, 0x3FF0000000000000, 0x4000000000000000, 0x4008000000000000,
              0x400921FB54442D18],
          1: [0x4000000000000000, 0x4080000000000000, 0x4100000000000000, 0x4140000000000000,
              0x41490FDAA22168C2],
          2: [0x4000000000000000, 0x4010000000000000, 0x4020000000000000, 0x4028000000000000,
              0x402921FB54442D18],
          3: [0x4080000000000000, 0x4110000000000000, 0x4120000000000000, 0x4130000000000000,
              0x413243F6A8885A31]}
    t = []
    for a in range(64):
        sel, fmt, isint = a & 7, (a >> 3) & 3, a >> 5
        if not isint and sel >= 3:
            t.append(fp[fmt][sel - 3])
        else:
            t.append({3: M64 if isint else 0, 4: 1, 5: 2, 6: 3, 7: 1 << 63}.get(sel, 0))
    return t


def operand_mux(p):
    c = p.circuit('am29327_operand_mux', 'operand_mux')
    c.input('sel', 4), c.input('isint'), c.input('fmt', 2), c.input('r', 64), c.input('rdbl')
    c.input('s', 64), c.input('sdbl')
    for i in range(8):
        c.input('RF%d' % i, 64)
    for i in range(8):
        c.input('RF%d_DBL' % i)
    c.output('w', 64), c.output('dbl')
    k = lambda v, w=1: K(c, v, w)                                   # noqa: E731
    s20, s3 = c.bits('sel', 4, [(0, 2), (3, 3)])
    a = c.join([s20, 'fmt', 'isint'], [3, 2, 1])
    t = constants()
    lo, hi = c.tmp('klo'), c.tmp('khi')
    c.rom(a, lo, 6, 32, [v & 0xFFFFFFFF for v in t], label='CONST_LO')
    c.rom(a, hi, 6, 32, [v >> 32 for v in t], label='CONST_HI')
    kk = c.join([lo, hi], [32, 32])
    low = c.mux(s20, ['r', 's'] + [kk] * 6, width=64)
    lowd = c.mux(s20, ['rdbl', 'sdbl'] + [k(1)] * 6)
    c.mux(s3, [low, c.mux(s20, ['RF%d' % i for i in range(8)], width=64)], out='w', width=64)
    c.mux(s3, [lowd, c.mux(s20, ['RF%d_DBL' % i for i in range(8)])], out='dbl')
    return c


def f_register(p):
    c = p.circuit('am29327_f_register', 'f_register')
    c.input('CLK'), c.input('ENF_n'), c.input('M17'), c.input('d', 64), c.output('q', 64)
    c.add('Register', [('width', 64)], label='F', q='f', d='d', clk='CLK', en=c.NOT('ENF_n'))
    c.mux('M17', ['f', 'd'], out='q', width=64)
    return c


def status_register(p):
    c = p.circuit('am29327_status_register', 'status_register')
    c.input('CLK'), c.input('M18'), c.input('d', 7), c.output('q', 7)
    c.add('Register', [('width', 7)], label='STATUS', q='st', d='d', clk='CLK')
    c.mux('M18', ['st', 'd'], out='q', width=7)
    return c


def output_mux(p):
    c = p.circuit('am29327_output_mux', 'output_mux')
    c.input('FSEL'), c.input('f', 64), c.output('y', 32)
    lo, hi = c.bits('f', 64, [(0, 31), (32, 63)])
    c.mux('FSEL', [lo, hi], out='y', width=32)
    return c


def ms_comparator(p):
    c = p.circuit('am29327_ms_comparator', 'ms_comparator')
    c.input('SLAVE'), c.input('OEF_n'), c.input('OES_n'), c.input('f', 32), c.input('fl', 7)
    c.input('F_in', 32), c.input('FL_in', 7)
    c.output('F_oe'), c.output('FL_oe'), c.output('MSERR')
    c.AND(c.NOT('OEF_n'), 'SLAVE', out='F_oe')
    c.AND(c.NOT('OES_n'), 'SLAVE', out='FL_oe')
    ef = c.NOT(cmpn(c, 'F_in', 'f', 32, 'eq'))
    el = c.NOT(cmpn(c, 'FL_in', 'fl', 7, 'eq'))
    c.expr('~OEF_n & %s | ~OES_n & %s' % (ef, el), out='MSERR')
    return c


PINS_IN = [('CLK', 1), ('R', 32), ('S', 32), ('SDR', 1), ('SDS', 1), ('ENR_n', 1),
           ('ENS_n', 1), ('ENF_n', 1), ('ENRF_n', 1), ('ENI_n', 1), ('PSEL', 4), ('QSEL', 4),
           ('TSEL', 4), ('RM', 3), ('I', 14), ('SDF', 1), ('RFSEL', 3), ('FSEL', 1),
           ('OEF_n', 1), ('OES_n', 1), ('SLAVE', 1), ('F_in', 32), ('FL_in', 7)]
PINS_OUT = [('F_out', 32), ('F_oe', 1), ('FL_out', 7), ('FL_oe', 1), ('MSERR', 1)]
ALU_IN = [('CLK', 1), ('mode', 21), ('I', 14), ('RM', 3), ('SDF', 1), ('TSEL', 4), ('P', 64),
          ('Q', 64), ('T', 64), ('pdbl', 1), ('qdbl', 1), ('tdbl', 1)]
ALU_OUT = [('tsel_e', 4), ('tint_e', 1), ('Y', 64), ('Yfl', 7), ('Ysdf', 1)]


def build():
    p = circ.Project('am29327', sim_limit=20000)     # the ALU is thousands of gates deep
    t = p.circuit('am29327', 'Am29C327')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    mode = 'mode'
    M14, M15, M16, M17, M18 = t.bits(mode, 21, [(14, 14), (15, 15), (16, 16), (17, 17), (18, 18)])
    t.sub(operand_router(p), CLK='CLK', R='R', S='S', M14=M14, M15=M15, M16=M16, r_d='r_d',
          s_d='s_d')
    reg = operand_register(p)
    t.sub(reg, CLK='CLK', EN_n='ENR_n', d='r_d', sd='SDR', q='r_q', dbl='r_dbl')
    t.sub(reg, CLK='CLK', EN_n='ENS_n', d='s_d', sd='SDS', q='s_q', dbl='s_dbl')
    t.sub(instruction_register(p), CLK='CLK', ENI_n='ENI_n', PSEL_d='PSEL', QSEL_d='QSEL',
          TSEL_d='TSEL', RM_d='RM', I_d='I', SDF_d='SDF', PSEL='ir_psel', QSEL='ir_qsel',
          TSEL='ir_tsel', RM='ir_rm', I='ir_i', SDF='ir_sdf')
    ir40, ir5 = t.bits('ir_i', 14, [(0, 4), (5, 5)])
    t.sub(mode_register(p), CLK='CLK', load=cmpk(t, ir40, 5, 'eq', 31), R='R', mode=mode)
    rf = {'RF%d' % i: 'rf%d' % i for i in range(8)}
    rf.update({'RF%d_DBL' % i: 'rf%d_dbl' % i for i in range(8)})
    t.sub(register_file(p), CLK='CLK', ENRF_n='ENRF_n', RFSEL='RFSEL', d='y', sd='y_sdf', **rf)
    fmt = t.bits(mode, 21, [(0, 1)])[0]
    om = operand_mux(p)
    for x, sel, isint in (('p', 'ir_psel', ir5), ('q', 'ir_qsel', ir5), ('t', 't_sel', 'tint')):
        t.sub(om, sel=sel, isint=isint, fmt=fmt, r='r_q', rdbl='r_dbl', s='s_q', sdbl='s_dbl',
              w=x, dbl=x + '_dbl', **rf)
    t.sub(alu(p), CLK='CLK', mode=mode, I='ir_i', RM='ir_rm', SDF='ir_sdf', TSEL='ir_tsel',
          P='p', Q='q', T='t', pdbl='p_dbl', qdbl='q_dbl', tdbl='t_dbl', tsel_e='t_sel',
          tint_e='tint', Y='y', Yfl='yfl', Ysdf='y_sdf')
    t.sub(f_register(p), CLK='CLK', ENF_n='ENF_n', M17=M17, d='y', q='f')
    t.sub(status_register(p), CLK='CLK', M18=M18, d='yfl', q='FL_out')
    t.sub(output_mux(p), FSEL='FSEL', f='f', y='F_out')
    t.sub(ms_comparator(p), SLAVE='SLAVE', OEF_n='OEF_n', OES_n='OES_n', f='F_out', fl='FL_out',
          F_in='F_in', FL_in='FL_in', F_oe='F_oe', FL_oe='FL_oe', MSERR='MSERR')
    return p


# -------------------------------------------------------------------- tests
def alu_vectors(cycles, seed):
    buf_ = io.StringIO()
    with contextlib.redirect_stdout(buf_):
        model.alu_gen(cycles, seed)
    v = circ.Vectors(ALU_IN + ALU_OUT)
    for line in buf_.getvalue().split('\n'):
        if not line.strip():
            continue
        m, I, rm, sdf, P, pd, Q, qd, T, td = (int(x, 16) for x in line.split())
        w, fl = model.alu(dict(I=I, RM=rm, SDF=sdf), dict(P=(P, pd), Q=(Q, qd), T=(T, td)),
                          model.mbits(m))
        v.row(dict(CLK=0, mode=m, I=I, RM=rm, SDF=sdf, TSEL=0, P=P, Q=Q, T=T, pdbl=pd, qdbl=qd,
                   tdbl=td, Y=w, Yfl=fl))
    return v


def chip_vectors(cycles, seed):
    buf_ = io.StringIO()
    with contextlib.redirect_stdout(buf_):
        model.gen(cycles, seed)
    chip = model.Chip()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    off = dict(ENI_n=1, ENR_n=1, ENS_n=1, ENF_n=1, ENRF_n=1)
    v.row(dict(off, CLK=0))                   # pins start LOW: no false rising edge
    v.row(dict(off, CLK=1))
    ctrl = [n for n, _ in PINS_IN if n not in ('CLK', 'R', 'S', 'F_in', 'FL_in')]
    for line in buf_.getvalue().split('\n'):
        if not line.strip():
            continue
        s = {kk: int(x, 16) for kk, x in zip(model.FIELDS, line.split())}
        y, _ = chip.result()
        _, f, fl = chip.outputs(s, y)
        out = chip.line(s)
        f_oe = not s['OEF_n'] and s['SLAVE']
        fl_oe = not s['OES_n'] and s['SLAVE']
        f_in = s['F_x'] if s['FORCE'] & 1 else (f if f_oe else 0)
        fl_in = s['FL_x'] if s['FORCE'] & 2 else (fl if fl_oe else 0)
        cs = {n: s[n] for n in ctrl}
        v.row(dict(cs, CLK=1, R=s['R1'], S=s['S1']))
        v.row(dict(cs, CLK=0, R=s['R1'], S=s['S1']))
        v.row(dict(cs, CLK=0, R=s['R2'], S=s['S2'], F_in=f_in or 0, FL_in=fl_in or 0,
                   **dict(zip([n for n, _ in PINS_OUT], out))))
        v.row(dict(cs, CLK=1, R=s['R2'], S=s['S2'], F_in=f_in or 0, FL_in=fl_in or 0))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 2000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    path = os.path.join(root, 'logisim', 'am29327.circ')
    rc = circ.main(build, path, os.path.join(root, 'build', 'logisim_alu_vectors.txt'),
                   circuit='am29327_alu', vectors=lambda: alu_vectors(cycles, seed))
    if rc == 0 and '--no-test' not in sys.argv:
        vec = os.path.join(root, 'build', 'logisim_vectors.txt')
        chip_vectors(cycles, seed).write(vec)
        rc = 1 if circ.run_tests(path, 'am29327', vec) else 0
        print('LOGISIM TEST PASSED' if rc == 0 else 'LOGISIM TEST FAILED')
    sys.exit(rc)
