#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29325, block level
(logisim/am29325.circ).

One subcircuit per RTL module (rtl/am29325_<unit>.v), the floating-point
ALU included: unpack, operation (alignment, add/subtract, normalise,
multiply, the conversions and the special-operand cases), rounding and
exception. It is the RTL's arithmetic drawn with Logisim's adders,
multiplier, shifters and comparators, up to 64 bits wide: the RTL's
115-bit alignment shift becomes a 64-bit shift of the smaller mantissa
plus a sticky test of the bits it drops, and its 128-bit integer shift a
64-bit shift plus the same test. Priority cases are multiplexer chains.

The test runs the reference model (tools/am29325_model.py) on its random
stimulus, four rows per line as in tb/tb_am29325.v: controls with R1/S1 and
CLK HIGH, CLK falls (the 16-bit holding registers load), R2/S2, outputs
checked with CLK LOW, then CLK rises and the outputs are checked again.

Usage: LOGISIM_JAR=... am29325_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29325_model as model  # noqa: E402

M64 = (1 << 64) - 1
QNAN, RESV = 0x7FA00000, 0x80000000


def chain(c, cases, default, width):
    """cases [(cond, value)] in priority order, else default."""
    v = default
    for cond, val in reversed(cases):
        v = c.mux(cond, [v, val], width=width)
    return v


def cmp(c, a, b, w, kind, signed=False):
    """a <kind> b, kind in gt, eq, lt."""
    o = c.tmp(kind)
    c.add('Comparator', [('width', w), ('mode', 'twosComplement' if signed else 'unsigned')],
          a=a, b=b, **{kind: o})
    return o


def add(c, a, b, w, kind='Adder', cin=None, cout=None):
    o = c.tmp('s')
    conn = dict(a=a, b=b, out=o)
    if cin is not None:
        conn['cin'] = cin                  # a Subtractor's borrow in, under the same name
    if cout is not None:
        conn['cout'] = cout
    c.add(kind, [('width', w)], **conn)
    return o


def shift(c, x, dist, w, kind):
    o = c.tmp('sh')
    c.add('Shifter', [('width', w), ('shift', kind)], out=o, dist=dist, **{'in': x})
    return o


def nonzero(c, x, w):
    return c.NOT(cmp(c, x, c.const(0, w), w, 'eq'))


def clz(c, v, w, zero_value, out_w):
    """Leading zeros of v (w bits); zero_value when v is 0."""
    bits = c.split(v, w)
    n = c.const(zero_value, out_w)
    for i in range(w):
        n = c.mux(bits[i], [n, c.const(w - 1 - i, out_w)], width=out_w)
    return n


def unpack(p):
    c = p.circuit('am29325_unpack', 'unpack')
    c.input('W', 32), c.input('DEC')
    c.output('SIGN'), c.output('X', 12), c.output('M', 24)
    for n in ('ZERO', 'INF', 'NAN', 'SNAN', 'RESV'):
        c.output(n)
    sign, e, f, f22 = c.bits('W', 32, [(31, 31), (23, 30), (0, 22), (22, 22)])
    c.add('Buffer', out='SIGN', **{'in': sign})
    bias = c.mux('DEC', [c.const(127, 12), c.const(129, 12)], width=12)
    c.add('Subtractor', [('width', 12)], a=c.join([e, c.const(0, 4)], [8, 4]), b=bias, out='X')
    c.join([f, c.const(1)], [23, 1], out='M')
    e0 = cmp(c, e, c.const(0, 8), 8, 'eq')
    e255 = cmp(c, e, c.const(255, 8), 8, 'eq')
    f0 = cmp(c, f, c.const(0, 23), 23, 'eq')
    c.expr('%s & ~(DEC & %s)' % (e0, sign), out='ZERO')
    c.expr('DEC & %s & %s' % (e0, sign), out='RESV')
    c.expr('~DEC & %s & %s' % (e255, f0), out='INF')
    c.expr('~DEC & %s & ~%s' % (e255, f0), out='NAN')
    c.AND('NAN', f22, out='SNAN')
    return c


def word(c, spec, sf, sw):
    """{SPEC, SF, SW} as one 39-bit net."""
    return c.join([sw, sf, spec], [32, 6, 1])


def operation(p):
    c = p.circuit('am29325_operation', 'operation')
    c.input('OP', 3), c.input('DEC'), c.input('RND', 2), c.input('PROJ')
    c.input('R', 32), c.input('S', 32)
    for s in 'AB':
        c.input(s + 'S'), c.input(s + 'X', 12), c.input(s + 'M', 24)
        for n in ('Z', 'I', 'N', 'SN', 'R'):
            c.input(s + n)
    c.output('SPEC'), c.output('SW', 32), c.output('SF', 6), c.output('SIGN'), c.output('X', 12)
    c.output('MAN', 64), c.output('STICKY'), c.output('IDEST')
    k = c.const
    c.add('Decoder', [('select', 3)], sel='OP', **{'out%d' % i: 'op%d' % i for i in (1, 2, 3, 5)})
    two = 'op3'
    sa = c.expr('~%s & AS' % two, out='sa')
    xa = c.mux(two, ['AX', k(1, 12)], out='xa', width=12)
    ma = c.mux(two, ['AM', k(0x800000, 24)], out='ma', width=24)
    for n in ('Z', 'I', 'N', 'SN', 'R'):
        c.expr('~%s & A%s' % (two, n), out=n.lower() + 'a')
    sb = c.XOR('BS', c.OR('op1', two), out='sb')
    a_ge = c.OR('BZ', cmp(c, xa, 'BX', 12, 'gt', True),
                c.AND(cmp(c, xa, 'BX', 12, 'eq'), c.NOT(cmp(c, ma, 'BM', 24, 'lt'))))
    a_big = c.AND(c.NOT('za'), a_ge, out='a_big')
    s_big = c.mux(a_big, [sb, sa], out='s_big')
    s_sml = c.mux(a_big, [sa, sb])
    x_big = c.mux(a_big, ['BX', xa], width=12)
    x_sml = c.mux(a_big, [xa, 'BX'], width=12)
    z24 = k(0, 24)
    bmz = c.mux('BZ', ['BM', z24], width=24)
    m_big = c.mux(a_big, [bmz, ma], width=24)
    m_sml = c.mux(a_big, [c.mux('za', [ma, z24], width=24), bmz], width=24)
    dd = add(c, x_big, x_sml, 12, 'Subtractor')
    d = c.mux(c.OR('za', 'BZ', cmp(c, dd, k(63, 12), 12, 'gt')),
              [c.bits(dd, 12, [(0, 5)])[0], k(63, 6)], width=6)
    # alignment: {m_sml, 91'b0} >> d; bits 114..64 kept, the rest only as sticky
    w64 = c.join([k(0, 27), m_sml, k(0, 13)], [27, 24, 13])
    b_al = c.bits(shift(c, w64, d, 64, 'lr'), 64, [(0, 50)])[0]
    dropped = c.AND(w64, c.NOT(shift(c, k(M64, 64), d, 64, 'll'), width=64), width=64)
    b_st = nonzero(c, dropped, 64)
    eff_sub = c.XOR(s_big, s_sml)
    big52 = c.join([k(0, 27), m_big, k(0)], [27, 24, 1])
    al52 = c.join([b_al, k(0)], [51, 1])
    total = c.mux(eff_sub, [add(c, big52, al52, 52, cin=k(0)),
                            add(c, big52, al52, 52, 'Subtractor', cin=b_st)], out='sum',
                  width=52)
    lz = clz(c, total, 52, 52, 6)
    sum_n = c.bits(shift(c, c.join([total, k(0, 12)], [52, 12]), lz, 64, 'll'), 64,
                   [(0, 51)])[0]
    sum_zero = cmp(c, total, k(0, 52), 52, 'eq')
    plo, phi = c.tmp('plo'), c.tmp('phi')
    c.add('Multiplier', [('width', 24)], a='AM', b='BM', out=plo, cout=phi)
    prod = c.join([plo, phi], [24, 24], out='prod')
    p47, p46 = c.bits(prod, 48, [(47, 47), (0, 46)])
    r31 = c.bits('R', 32, [(31, 31)])[0]
    mag = c.mux(r31, ['R', add(c, k(0, 32), 'R', 32, 'Subtractor')], width=32)
    lzi = clz(c, mag, 32, 0, 5)
    mag_n = shift(c, mag, lzi, 32, 'll')
    quiet_r = c.join([c.bits('R', 32, [(0, 20)])[0], k(1), k(0),
                      c.bits('R', 32, [(23, 30)])[0], k(0)], [21, 1, 1, 8, 1])
    quiet_s = c.join([c.bits('S', 32, [(0, 20)])[0], k(1), k(0),
                      c.bits('S', 32, [(23, 30)])[0], k(0)], [21, 1, 1, 8, 1])
    one, zero = k(1), k(0)
    z32 = k(0, 32)
    F_INV, F_NAN, F_ZER = k(0b100001, 6), k(0b000001, 6), k(0b000010, 6)
    F_NONE = k(0, 6)
    inf = k(0x7F800000, 31)
    ax70, am22 = c.bits('AX', 12, [(0, 7)])[0], c.bits('AM', 24, [(0, 22)])[0]

    # IEEE-TO-DEC (6) and DEC-TO-IEEE (7)
    ax_ge127 = c.NOT(cmp(c, 'AX', k(127, 12), 12, 'lt', True))
    w6 = chain(c, [('AN', word(c, one, F_INV, k(RESV, 32))),
                   (c.OR('AI', c.AND(c.NOT('AZ'), ax_ge127)),
                    word(c, one, k(0b010101, 6), k(RESV, 32))),
                   ('AZ', word(c, one, F_ZER, z32))],
               word(c, one, F_NONE, c.join([am22, add(c, ax70, k(129, 8), 8), 'AS'],
                                           [23, 8, 1])), 39)
    w7 = chain(c, [('AR', word(c, one, F_INV, k(QNAN, 32))),
                   ('AZ', word(c, one, F_ZER, z32)),
                   (cmp(c, 'AX', k(-126 & 0xFFF, 12), 12, 'lt', True),
                    word(c, one, k(0b001110, 6), c.join([k(0, 31), 'AS'], [31, 1])))],
               word(c, one, F_NONE, c.join([am22, add(c, ax70, k(127, 8), 8), 'AS'],
                                           [23, 8, 1])), 39)
    # INT-TO-FP (4), FP-TO-INT (5)
    r_zero = cmp(c, 'R', z32, 32, 'eq')
    nospec = word(c, zero, F_NONE, z32)
    w4 = c.mux(r_zero, [nospec, word(c, one, F_ZER, z32)], width=39)
    w5 = chain(c, [('AR', word(c, one, F_NAN, 'R')), ('AN', word(c, one, F_INV, quiet_r)),
                   ('AI', word(c, one, F_INV, k(QNAN, 32))), ('AZ', word(c, one, F_ZER, z32))],
               nospec, 39)
    # R+S, R-S, R*S, 2-S
    nan_w = word(c, one, c.mux(c.expr('na & sna | BN & BSN'), [F_NAN, F_INV], width=6),
                 c.mux('na', [quiet_s, quiet_r], width=32))
    sab = c.XOR(sa, 'BS')
    any_z = c.OR('za', 'BZ')
    wm = chain(c, [(c.OR('ia', 'BI'),
                    c.mux(any_z, [word(c, one, F_NONE, c.join([inf, sab], [31, 1])),
                                  word(c, one, F_INV, k(QNAN, 32))], width=39)),
                   (any_z, word(c, one, F_ZER, c.join([k(0, 31), c.AND(sab, c.NOT('DEC'))],
                                                      [31, 1])))], nospec, 39)
    rnd1 = cmp(c, 'RND', k(1, 2), 2, 'eq')
    zsign = c.AND(c.NOT('DEC'), c.mux(c.XNOR(sa, sb), [rnd1, sa]))
    wa = chain(c, [(c.OR('ia', 'BI'),
                    c.mux(c.expr('ia & BI & (%s | PROJ)' % c.XOR(sa, sb)),
                          [word(c, one, F_NONE, c.join([inf, c.mux('ia', [sb, sa])], [31, 1])),
                           word(c, one, F_INV, k(QNAN, 32))], width=39)),
                   (c.AND(sum_zero, c.NOT(b_st)),
                    word(c, one, F_ZER, c.join([k(0, 31), zsign], [31, 1])))], nospec, 39)
    wmath = chain(c, [('ra', word(c, one, F_NAN, 'R')), ('BR', word(c, one, F_NAN, 'S')),
                      (c.OR('na', 'BN'), nan_w)], c.mux('op2', [wa, wm], width=39), 39)
    w = c.mux('OP', [wmath, wmath, wmath, wmath, w4, w5, w6, w7], width=39)
    sw, sf, spec = c.bits(w, 39, [(0, 31), (32, 37), (38, 38)])
    c.add('Buffer', [('width', 32)], out='SW', **{'in': sw})
    c.add('Buffer', [('width', 6)], out='SF', **{'in': sf})
    c.add('Buffer', out='SPEC', **{'in': spec})
    # values for the rounding stage
    xadd = add(c, add(c, x_big, k(1, 12), 12), c.join([lz, k(0, 6)], [6, 6]), 12, 'Subtractor')
    xmul = add(c, xa, 'BX', 12, cin=p47)
    xi2f = add(c, k(31, 12), c.join([lzi, k(0, 7)], [5, 7]), 12, 'Subtractor')
    mana = c.join([k(0, 12), sum_n], [12, 52])
    manm = c.mux(p47, [c.join([k(0, 17), p46], [17, 47]), c.join([k(0, 16), prod], [16, 48])],
                 width=64)
    mani = c.join([z32, mag_n], [32, 32])
    manf = c.join([k(0, 40), 'AM'], [40, 24])
    z12, z64 = k(0, 12), k(0, 64)
    c.mux('OP', [s_big, s_big, sab, s_big, r31, 'AS', zero, zero], out='SIGN')
    c.mux('OP', [xadd, xadd, xmul, xadd, xi2f, 'AX', z12, z12], out='X', width=12)
    c.mux('OP', [mana, mana, manm, mana, mani, manf, z64, z64], out='MAN', width=64)
    c.mux('OP', [b_st, b_st, zero, b_st, zero, zero, zero, zero], out='STICKY')
    c.add('Buffer', out='IDEST', **{'in': 'op5'})
    return c


def up(c, rnd, dec, neg, lsb, g, rest):
    gr = c.OR(g, rest)
    return c.mux(rnd, [c.AND(g, c.OR(rest, lsb, dec)), c.AND(neg, gr), c.AND(c.NOT(neg), gr),
                       c.const(0)])


def rounding(p):
    c = p.circuit('am29325_rounding', 'rounding')
    c.input('DEC'), c.input('RND', 2), c.input('SIGN'), c.input('X', 12), c.input('MAN', 64)
    c.input('STICKY'), c.input('IDEST')
    c.output('XR', 12), c.output('MR', 23), c.output('INEXACT'), c.output('INT', 32)
    c.output('INT_OVF')
    k = c.const
    m_hi, m40, g_f, m_lo = c.bits('MAN', 64, [(40, 63), (40, 40), (39, 39), (0, 38)])
    rest_f = c.OR(nonzero(c, m_lo, 39), 'STICKY')
    kr24 = c.tmp('kr24')
    kr = add(c, m_hi, k(0, 24), 24, cin=up(c, 'RND', 'DEC', 'SIGN', m40, g_f, rest_f),
             cout=kr24)
    c.mux(kr24, [c.bits(kr, 24, [(0, 22)])[0], k(0, 23)], out='MR', width=23)
    c.add('Adder', [('width', 12)], a='X', b=k(0, 12), cin=kr24, out='XR')
    big = cmp(c, 'X', k(31, 12), 12, 'gt', True)
    tiny = cmp(c, 'X', k(-32 & 0xFFF, 12), 12, 'lt', True)
    sh = add(c, k(31, 6), c.bits('X', 12, [(0, 5)])[0], 6, 'Subtractor')
    m2 = shift(c, 'MAN', sh, 64, 'lr')
    ip0, g0, r0 = c.bits(m2, 64, [(32, 63), (31, 31), (0, 30)])
    dropped = c.AND('MAN', c.NOT(shift(c, k(M64, 64), sh, 64, 'll'), width=64), width=64)
    ip = c.mux(tiny, [ip0, k(0, 32)], width=32)
    g_i = c.AND(c.NOT(tiny), g0)
    rest_i = c.OR(tiny, nonzero(c, r0, 31), nonzero(c, dropped, 64))
    ipl = c.bits(ip, 32, [(0, 0)])[0]
    mag = add(c, c.join([ip, k(0)], [32, 1]), k(0, 33), 33,
              cin=up(c, 'RND', 'DEC', 'SIGN', ipl, g_i, rest_i))
    over = c.mux('SIGN', [cmp(c, mag, k(0x7FFFFFFF, 33), 33, 'gt'),
                          cmp(c, mag, k(0x80000000, 33), 33, 'gt')])
    c.OR(big, over, out='INT_OVF')
    m32 = c.bits(mag, 33, [(0, 31)])[0]
    c.mux('SIGN', [m32, add(c, k(0, 32), m32, 32, 'Subtractor')], out='INT', width=32)
    c.mux('IDEST', [c.OR(g_f, rest_f), c.OR(g_i, rest_i)], out='INEXACT')
    return c


def exception(p):
    c = p.circuit('am29325_exception', 'exception')
    c.input('DEC'), c.input('SPEC'), c.input('SW', 32), c.input('SF', 6), c.input('IDEST')
    c.input('SIGN'), c.input('XR', 12), c.input('MR', 23), c.input('INEXACT'), c.input('INT', 32)
    c.input('INT_OVF')
    c.output('F', 32), c.output('FLAGS', 6)
    k = c.const
    ovf = c.mux('DEC', [cmp(c, 'XR', k(127, 12), 12, 'gt', True),
                        cmp(c, 'XR', k(126, 12), 12, 'gt', True)])
    unf = c.mux('DEC', [cmp(c, 'XR', k(-126 & 0xFFF, 12), 12, 'lt', True),
                        cmp(c, 'XR', k(-128 & 0xFFF, 12), 12, 'lt', True)])
    ndec = c.NOT('DEC')
    int_zero = cmp(c, 'INT', k(0, 32), 32, 'eq')
    xr70 = c.bits('XR', 12, [(0, 7)])[0]
    exp8 = add(c, xr70, c.mux('DEC', [k(127, 8), k(129, 8)], width=8), 8)

    def wf(f, fl):
        return c.join([f, fl], [32, 6])
    flags = lambda bits: c.join(bits, [1] * 6)                       # noqa: E731
    z = k(0)
    out = chain(c, [
        ('SPEC', wf('SW', 'SF')),
        (c.AND('IDEST', 'INT_OVF'),
         wf(c.mux('DEC', [k(QNAN, 32), k(RESV, 32)], width=32), k(0b100001, 6))),
        ('IDEST', wf('INT', flags([z, int_zero, 'INEXACT', z, z, z]))),
        (ovf, wf(c.mux('DEC', [c.join([k(0x7F800000, 31), 'SIGN'], [31, 1]), k(RESV, 32)],
                       width=32), flags(['DEC', z, k(1), z, k(1), z]))),
        (unf, wf(c.join([k(0, 31), c.AND('SIGN', ndec)], [31, 1]), k(0b001110, 6)))],
        wf(c.join(['MR', exp8, 'SIGN'], [23, 8, 1]), flags([z, z, 'INEXACT', z, z, z])), 38)
    f, fl = c.bits(out, 38, [(0, 31), (32, 37)])
    c.add('Buffer', [('width', 32)], out='F', **{'in': f})
    c.add('Buffer', [('width', 6)], out='FLAGS', **{'in': fl})
    return c


def alu(p):
    c = p.circuit('am29325_alu', 'alu')
    c.input('OP', 3), c.input('IEEE'), c.input('RND', 2), c.input('PROJ'), c.input('R', 32)
    c.input('S', 32), c.output('F', 32), c.output('FLAGS', 6)
    dec = c.NOT('IEEE', out='dec')
    r_dec = c.mux('OP', [dec] * 6 + [c.const(0), c.const(1)], out='r_dec')
    up_ = unpack(p)
    names = ('SIGN', 'X', 'M', 'ZERO', 'INF', 'NAN', 'SNAN', 'RESV')
    keys = ('S', 'X', 'M', 'Z', 'I', 'N', 'SN', 'R')
    c.sub(up_, W='R', DEC=r_dec, **{n: 'a' + k.lower() for n, k in zip(names, keys)})
    c.sub(up_, W='S', DEC=dec, **{n: 'b' + k.lower() for n, k in zip(names, keys)})
    conn = {s + k: s.lower() + k.lower() for s in 'AB' for k in keys}
    c.sub(operation(p), OP='OP', DEC=dec, RND='RND', PROJ='PROJ', R='R', S='S', SPEC='spec',
          SW='sw', SF='sf', SIGN='sign', X='x', MAN='man', STICKY='sticky', IDEST='idest',
          **conn)
    c.sub(rounding(p), DEC=dec, RND='RND', SIGN='sign', X='x', MAN='man', STICKY='sticky',
          IDEST='idest', XR='xr', MR='mr', INEXACT='inexact', INT='int_v', INT_OVF='int_ovf')
    c.sub(exception(p), DEC=dec, SPEC='spec', SW='sw', SF='sf', IDEST='idest', SIGN='sign',
          XR='xr', MR='mr', INEXACT='inexact', INT='int_v', INT_OVF='int_ovf', F='F',
          FLAGS='FLAGS')
    return c


def io_mux(p):
    c = p.circuit('am29325_io_mux', 'io_mux')
    c.input('CLK'), c.input('S16'), c.input('ONEBUS'), c.input('RBUS', 32), c.input('SBUS', 32)
    c.output('RIN', 32), c.output('SIN', 32)
    c.add('Register', [('width', 16), ('trigger', 'falling')], label='TR', q='tr', clk='CLK',
          d=c.bits('RBUS', 32, [(0, 15)])[0])
    c.add('Register', [('width', 32), ('trigger', 'falling')], label='TS', q='ts', d='SBUS',
          clk='CLK')
    rhi, shi = c.bits('RBUS', 32, [(16, 31)])[0], c.bits('SBUS', 32, [(16, 31)])[0]
    c.mux('S16', ['RBUS', c.join(['tr', rhi], [16, 16])], out='RIN', width=32)
    s = c.mux('ONEBUS', ['SBUS', 'ts'], width=32)
    c.mux('S16', [s, c.join([c.bits('ts', 32, [(0, 15)])[0], shi], [16, 16])], out='SIN',
          width=32)
    return c


def r_mux(p):
    c = p.circuit('am29325_r_mux', 'r_mux')
    c.input('I4'), c.input('RIN', 32), c.input('FALU', 32), c.output('D', 32)
    c.mux('I4', ['RIN', 'FALU'], out='D', width=32)
    return c


def s_mux(p):
    c = p.circuit('am29325_s_mux', 's_mux')
    c.input('I3'), c.input('S', 32), c.input('FREG', 32), c.output('SP', 32)
    c.mux('I3', ['S', 'FREG'], out='SP', width=32)
    return c


def input_regs(p):
    c = p.circuit('am29325_input_regs', 'input_regs')
    c.input('CLK'), c.input('ENR_n'), c.input('ENS_n'), c.input('FT0')
    for n in ('RD', 'SD', 'RBUS', 'SBUS'):
        c.input(n, 32)
    c.output('R', 32), c.output('S', 32)
    c.add('Register', [('width', 32)], label='RR', q='rr', d='RD', clk='CLK', en=c.NOT('ENR_n'))
    c.add('Register', [('width', 32)], label='RS', q='rs', d='SD', clk='CLK', en=c.NOT('ENS_n'))
    c.mux('FT0', ['rr', 'RBUS'], out='R', width=32)
    c.mux('FT0', ['rs', 'SBUS'], out='S', width=32)
    return c


def output_regs(p):
    c = p.circuit('am29325_output_regs', 'output_regs')
    c.input('CLK'), c.input('ENF_n'), c.input('FT1'), c.input('FALU', 32), c.input('FLALU', 6)
    c.output('FREG', 32), c.output('FOUT', 32), c.output('FLOUT', 6)
    en = c.NOT('ENF_n')
    c.add('Register', [('width', 32)], label='F', q='FREG', d='FALU', clk='CLK', en=en)
    c.add('Register', [('width', 6)], label='FL', q='flreg', d='FLALU', clk='CLK', en=en)
    c.mux('FT1', ['FREG', 'FALU'], out='FOUT', width=32)
    c.mux('FT1', ['flreg', 'FLALU'], out='FLOUT', width=6)
    return c


def f_bus(p):
    c = p.circuit('am29325_f_bus', 'f_bus')
    c.input('CLK'), c.input('OE_n'), c.input('S16'), c.output('OE_LO'), c.output('OE_HI')
    c.expr('~OE_n & (~S16 | CLK)', out='OE_LO')
    c.expr('~OE_n & (~S16 | ~CLK)', out='OE_HI')
    return c


FLAG_PINS = ['NAN', 'ZERO', 'INEXACT', 'UNDERFLOW', 'OVERFLOW', 'INVALID']     # bit 0 first
PINS_IN = [('CLK', 1), ('I', 5), ('IEEE', 1), ('RND', 2), ('PROJ', 1), ('S16', 1),
           ('ONEBUS', 1), ('FT0', 1), ('FT1', 1), ('ENR_n', 1), ('ENS_n', 1), ('ENF_n', 1),
           ('OE_n', 1), ('R', 32), ('S', 32)]
PINS_OUT = [('F_out', 32), ('F_oe_lo', 1), ('F_oe_hi', 1)] + [(n, 1) for n in FLAG_PINS[::-1]]


def build():
    p = circ.Project('am29325')
    t = p.circuit('am29325', 'Am29325')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    i20, i3, i4 = t.bits('I', 5, [(0, 2), (3, 3), (4, 4)])
    t.sub(io_mux(p), CLK='CLK', S16='S16', ONEBUS='ONEBUS', RBUS='R', SBUS='S', RIN='rin',
          SIN='sin')
    t.sub(r_mux(p), I4=i4, RIN='rin', FALU='falu', D='rd')
    t.sub(input_regs(p), CLK='CLK', ENR_n='ENR_n', ENS_n='ENS_n', FT0='FT0', RD='rd', SD='sin',
          RBUS='R', SBUS='S', R='r_op', S='s_op')
    t.sub(s_mux(p), I3=i3, S='s_op', FREG='freg', SP='sp')
    t.sub(alu(p), OP=i20, IEEE='IEEE', RND='RND', PROJ='PROJ', R='r_op', S='sp', F='falu',
          FLAGS='flalu')
    t.sub(output_regs(p), CLK='CLK', ENF_n='ENF_n', FT1='FT1', FALU='falu', FLALU='flalu',
          FREG='freg', FOUT='F_out', FLOUT='flout')
    t.sub(f_bus(p), CLK='CLK', OE_n='OE_n', S16='S16', OE_LO='F_oe_lo', OE_HI='F_oe_hi')
    for n, b in zip(FLAG_PINS, t.split('flout', 6)):
        t.add('Buffer', out=n, **{'in': b})
    return p


def vectors(cycles=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    chip = model.Chip()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    ctrl = ['I', 'IEEE', 'RND', 'PROJ', 'S16', 'ONEBUS', 'FT0', 'FT1', 'ENR_n', 'ENS_n',
            'ENF_n', 'OE_n']
    # Pins start LOW: raise the enables first, then CLK, so no register loads
    # before the first line.
    v.row(dict(CLK=0, ENR_n=1, ENS_n=1, ENF_n=1))
    v.row(dict(CLK=1, ENR_n=1, ENS_n=1, ENF_n=1))

    def outs(o):
        d = dict(F_out=o[0], F_oe_lo=o[1], F_oe_hi=o[2])
        d.update({n: o[3] >> b & 1 for b, n in enumerate(FLAG_PINS)})
        return d
    for line in buf.getvalue().split('\n'):
        if not line.strip():
            continue
        s = {k: int(x, 16) for k, x in zip(model.FIELDS, line.split())}
        o = chip.line(s)
        cs = {k: s[k] for k in ctrl}
        v.row(dict(cs, CLK=1, R=s['R1'], S=s['S1']))
        v.row(dict(cs, CLK=0, R=s['R1'], S=s['S1']))
        v.row(dict(cs, CLK=0, R=s['R2'], S=s['S2'], **outs(o[:4])))
        v.row(dict(cs, CLK=1, R=s['R2'], S=s['S2'], **outs(o[4:])))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29325.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
