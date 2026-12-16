#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29540 (logisim/am29540.circ), block level.

One subcircuit per RTL module (rtl/am29540_<unit>.v), built from shifters,
adders, comparators and muxes the way the RTL is written; spans and digit
reversal use 32-bit shifters where a shift can reach 16. The two set-up
latches are high-trigger registers; Am29540_CLK (../../Am29540_CLK/tools)
has edge-triggered ones instead.

The test runs the reference model's random stimulus (tools/am29540_model.py
gen), four rows per line as tb/tb_am29540.v orders it: the strobes closed,
then the new inputs, then the strobes as given with the outputs checked, then
the CP edge.

Usage: LOGISIM_JAR=... am29540_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29540_model as model  # noqa: E402


def shift(c, x, dist, kind, w=16, dw=4, out=None):
    """x shifted by dist; w=32 with dw=5 for shifts that can reach 16 or more."""
    o = out or c.tmp('sh')
    c.add('Shifter', [('width', w), ('shift', kind)], out=o, dist=dist, **{'in': x})
    return o


def lo16(c, x):
    return c.bits(x, 32, [(0, 15)])[0]


def ext32(c, x):
    return c.join([x, c.const(0, 16)], [16, 16])


def setup_latch(p, name, w, clocked):
    c = p.circuit(name, 'set-up latch' if not clocked else 'set-up register')
    c.input('SEL_n'), c.input('STRB_n'), c.input('D', w), c.output('Q', w)
    en = c.NOR('SEL_n', 'STRB_n')
    if clocked:
        c.input('CP')
        c.add('Register', [('width', w)], label='R', q='Q', d='D', clk='CP', en=en)
    else:
        c.add('Register', [('width', w), ('trigger', 'high')], label='R', q='Q', d='D', clk=en)
    return c


def geometry(p):
    c = p.circuit('am29540_geometry', 'geometry')
    c.input('TL', 4), c.input('RADIX4'), c.output('LG', 5), c.output('S_M1', 4)
    c.output('NB_M1', 16)
    t31 = c.bits('TL', 4, [(1, 3)])[0]
    lg4 = c.tmp('lg4')
    c.add('Adder', [('width', 5)], a=c.join([c.const(0), t31, c.const(0)], [1, 3, 1]),
          b=c.const(2, 5), out=lg4)
    lg2 = c.tmp('lg2')
    c.add('Adder', [('width', 5)], a=c.join(['TL', c.const(0)], [4, 1]), b=c.const(1, 5), out=lg2)
    c.mux('RADIX4', [lg2, lg4], out='LG', width=5)
    c.mux('RADIX4', ['TL', c.join([t31, c.const(0)], [3, 1])], out='S_M1', width=4)
    d = c.tmp('d')
    c.add('Subtractor', [('width', 5)], a=c.const(16, 5), b='LG', out=d)
    full = shift(c, c.const(0xFFFF, 16), c.bits(d, 5, [(0, 3)])[0], 'lr')
    shift(c, full, c.mux('RADIX4', [c.const(1, 4), c.const(2, 4)], width=4), 'lr', out='NB_M1')
    return c


def counter(p):
    c = p.circuit('am29540_butterfly_counter', 'butterfly counter')
    c.input('CP'), c.input('I', 2), c.input('S_M1', 4), c.input('NB_M1', 16)
    for n, w in (('P', 4), ('B', 16), ('ITCOMP', 1), ('FFTCOMP', 1), ('ODD', 1)):
        c.output(n, w)
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='p_q', b='S_M1', gt='pgt')
    c.mux('pgt', ['p_q', 'S_M1'], out='P', width=4)
    c.AND('b_q', 'NB_M1', out='B', width=16)
    c.add('Comparator', [('width', 16), ('mode', 'unsigned')], a='B', b='NB_M1', eq='ITCOMP')
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='P', b='S_M1', eq='plast')
    c.AND('ITCOMP', 'plast', out='FFTCOMP')
    c.XNOR(c.bit('S_M1', 4, 0), c.bit('P', 4, 0), out='ODD')
    p1, b1 = c.tmp('p1'), c.tmp('b1')
    c.add('Adder', [('width', 4)], a='P', b=c.const(1, 4), out=p1)
    c.add('Adder', [('width', 16)], a='B', b=c.const(1, 16), out=b1)
    pc = c.mux('ITCOMP', ['P', c.mux('FFTCOMP', [p1, c.const(0, 4)], width=4)], width=4)
    bc = c.mux('ITCOMP', [b1, c.const(0, 16)], width=16)
    z4, z16 = c.const(0, 4), c.const(0, 16)
    c.add('Register', [('width', 4)], label='PQ', q='p_q', clk='CP',
          d=c.mux('I', ['p_q', z4, z4, pc], width=4))
    c.add('Register', [('width', 16)], label='BQ', q='b_q', clk='CP',
          d=c.mux('I', ['b_q', z16, z16, bc], width=16))
    return c


def offsets(p):
    c = p.circuit('am29540_offset_register', 'offset registers')
    c.input('CP'), c.input('I', 2), c.input('AS_HI', 2), c.input('PORT', 16)
    c.output('OFFC', 16), c.output('OFFR', 16)
    i0, i1 = c.bit('I', 2, 0), c.bit('I', 2, 1)
    rst = c.AND(i0, c.NOT(i1))
    ld = c.AND(i1, c.NOT(i0))
    rv = c.AND(c.bit('AS_HI', 2, 0), c.bit('AS_HI', 2, 1))
    d = c.mux(rst, ['PORT', c.const(0, 16)], width=16)
    c.add('Register', [('width', 16)], label='OFFC', q='OFFC', d=d, clk='CP',
          en=c.OR(rst, c.AND(ld, c.NOT(rv))))
    c.add('Register', [('width', 16)], label='OFFR', q='OFFR', d=d, clk='CP',
          en=c.OR(rst, c.AND(ld, rv)))
    return c


def r_rp(c):
    r = c.mux('RADIX4', [c.const(1, 5), c.const(2, 5)], width=5)
    rp = c.mux('RADIX4', [c.join(['P', c.const(0)], [4, 1]), c.join([c.const(0), 'P'], [1, 4])],
               width=5)
    return r, rp


def sub5(c, a, b):
    o = c.tmp('d')
    c.add('Subtractor', [('width', 5)], a=a, b=b, out=o)
    return o


def d4(c, x):
    return c.bits(x, 5, [(0, 3)])[0]


def data_address(p):
    c = p.circuit('am29540_data_address', 'complex data addresses')
    for n, w in (('AS', 3), ('RADIX4', 1), ('PSD_n', 1), ('LG', 5), ('P', 4), ('B', 16),
                 ('OFFC', 16)):
        c.input(n, w)
    for n, w in (('ADDR', 16), ('G', 16), ('J', 16), ('KS', 5)):
        c.output(n, w)
    r, rp = r_rp(c)
    c.mux('PSD_n', [rp, sub5(c, sub5(c, 'LG', r), rp)], out='KS', width=5)
    ks = d4(c, 'KS')
    shift(c, 'B', ks, 'lr', out='G')
    c.AND('B', c.NOT(shift(c, c.const(0xFFFF, 16), ks, 'll'), width=16), out='J', width=16)
    mask = lo16(c, c.NOT(shift(c, c.const(0xFFFFFFFF, 32), 'LG', 'll', 32, 5), width=32))
    ksr = c.tmp('ksr')
    c.add('Adder', [('width', 5)], a='KS', b=r, out=ksr)
    base = c.OR(lo16(c, shift(c, ext32(c, 'G'), ksr, 'll', 32, 5)), 'J', width=16)
    q = c.join([c.bits('AS', 3, [(0, 1)])[0], c.const(0, 14)], [2, 14])
    inpl, alt = c.tmp('inpl'), c.tmp('alt')
    c.add('Adder', [('width', 16)], a=base, b=shift(c, q, ks, 'll'), out=inpl)
    c.add('Adder', [('width', 16)], a='B', b=shift(c, q, d4(c, sub5(c, 'LG', r)), 'll'), out=alt)
    nm = c.NOT(mask, width=16)
    c.OR(c.AND(c.mux(c.bit('AS', 3, 2), [inpl, alt], width=16), mask, width=16),
         c.AND('OFFC', nm, width=16), out='ADDR', width=16)
    return c


def digit_reverse(p):
    c = p.circuit('am29540_digit_reverse', 'digit reverse')
    c.input('X', 16), c.input('W', 5), c.input('RADIX4'), c.output('Y', 16)
    bits = c.split('X', 16)
    rb = c.join(bits[::-1], [1] * 16)
    digs = c.bits('X', 16, [(2 * k, 2 * k + 1) for k in range(8)])
    rd = c.join(digs[::-1], [2] * 8)
    wb = c.mux('RADIX4', ['W', c.join([c.const(0), c.bits('W', 5, [(0, 3)])[0]], [1, 4])],
               width=5)
    v = ext32(c, c.mux('RADIX4', [rb, rd], width=16))
    c.add('Buffer', [('width', 16)], out='Y',
          **{'in': lo16(c, shift(c, v, sub5(c, c.const(16, 5), wb), 'lr', 32, 5))})
    return c


def coefficient_address(p, rev):
    c = p.circuit('am29540_coefficient_address', 'coefficient addresses')
    for n, w in (('AS', 2), ('RADIX4', 1), ('PSD_n', 1), ('DIT', 1), ('LG', 5), ('S_M1', 4),
                 ('P', 4), ('G', 16), ('J', 16), ('KS', 5)):
        c.input(n, w)
    c.output('ADDR', 16)
    r, rp = r_rp(c)
    sp = c.tmp('sp')
    c.add('Subtractor', [('width', 4)], a='S_M1', b='P', out=sp)
    w = c.join([c.mux('DIT', [sp, 'P'], width=4), c.const(0)], [4, 1])
    c.sub(rev, X='G', W=w, RADIX4='RADIX4', Y='gr')
    c0 = shift(c, 'J', d4(c, rp), 'll')
    c1 = shift(c, 'gr', d4(c, rp), 'll')
    c2 = shift(c, 'gr', d4(c, 'KS'), 'll')
    c3 = shift(c, 'J', d4(c, sub5(c, sub5(c, 'LG', r), rp)), 'll')
    cc = c.mux(c.join(['PSD_n', 'DIT'], [1, 1]), [c1, c0, c3, c2], width=16, selw=2)
    c2x = shift(c, cc, c.const(1, 4), 'll')
    c3x = c.tmp('c3')
    c.add('Adder', [('width', 16)], a=cc, b=c2x, out=c3x)
    m = c.mux('AS', [cc, c2x, c3x, cc], width=16)
    ms = shift(c, m, d4(c, sub5(c, c.const(16, 5), 'LG')), 'll')
    mir = c.tmp('mir')                      # AS 11: 8000h minus the AS 8 address
    c.add('Subtractor', [('width', 16)], a=c.const(0x8000, 16), b=ms, out=mir)
    c.mux(c.AND(c.bit('AS', 2, 0), c.bit('AS', 2, 1)), [ms, mir], out='ADDR', width=16)
    return c


def rvi_address(p):
    c = p.circuit('am29540_rvi_address', 'RVI data addresses')
    for n, w in (('AS', 2), ('TL', 4), ('P', 4), ('B', 16), ('OFFR', 16)):
        c.input(n, w)
    c.output('ADDR', 16), c.output('KNZ')
    rl = c.tmp('rl')
    c.add('Adder', [('width', 5)], a=c.join(['TL', c.const(0)], [4, 1]), b=c.const(2, 5), out=rl)
    mask = lo16(c, c.NOT(shift(c, c.const(0xFFFFFFFF, 32), rl, 'll', 32, 5), width=32))
    hi = shift(c, 'B', 'P', 'lr')
    p2 = c.tmp('p2')
    c.add('Adder', [('width', 5)], a=c.join(['P', c.const(0)], [4, 1]), b=c.const(2, 5), out=p2)
    lowm = c.NOT(shift(c, c.const(0xFFFF, 16), 'P', 'll'), width=16)
    a = c.OR(lo16(c, shift(c, ext32(c, hi), p2, 'll', 32, 5)),
             shift(c, c.AND('B', lowm, width=16), c.const(1, 4), 'll'), width=16)
    d = c.OR(c.join([c.bit('AS', 2, 0), c.const(0, 15)], [1, 15]),
             c.mux(c.bit('AS', 2, 1), [c.const(0, 16), shift(c, c.const(2, 16), 'P', 'll')],
                   width=16), width=16)
    s = c.tmp('s')
    c.add('Adder', [('width', 16)], a=a, b=d, out=s)
    c.OR(c.AND(s, mask, width=16), c.AND('OFFR', c.NOT(mask, width=16), width=16), out='ADDR',
         width=16)
    w = c.tmp('w')
    c.add('Subtractor', [('width', 4)], a='TL', b='P', out=w)
    kz = c.AND(hi, c.NOT(shift(c, c.const(0xFFFF, 16), w, 'll'), width=16), width=16)
    c.add('Comparator', [('width', 16), ('mode', 'unsigned')], a=kz, b=c.const(0, 16), gt='KNZ')
    return c


def output_mux(p):
    c = p.circuit('am29540_output_mux', 'address select')
    for n, w in (('AS_HI', 2), ('OE_n', 1), ('DATA', 16), ('COEF', 16), ('RVI', 16), ('ODD', 1),
                 ('KNZ', 1)):
        c.input(n, w)
    c.output('A_out', 16), c.output('A_oe'), c.output('ODD_KNZ')
    c.mux('AS_HI', ['DATA', 'DATA', 'COEF', 'RVI'], out='A_out', width=16)
    c.NOT('OE_n', out='A_oe')
    c.mux(c.AND(c.bit('AS_HI', 2, 0), c.bit('AS_HI', 2, 1)), ['ODD', 'KNZ'], out='ODD_KNZ')
    return c


PINS_IN = [('CP', 1), ('TL', 4), ('TSEL_n', 1), ('TSTRB_n', 1), ('RADIX4', 1), ('PSD_n', 1),
           ('DIT', 1), ('SEL_n', 1), ('STRB_n', 1), ('I', 2), ('AS', 4), ('OE_n', 1),
           ('A_in', 16)]
PINS_OUT = [('A_out', 16), ('A_oe', 1), ('ODD', 1), ('ITCOMP', 1), ('FFTCOMP', 1)]


def build(name='am29540', clocked=False):
    p = circ.Project(name)
    t = p.circuit(name, 'Am29540' + ('_CLK' if clocked else ''))
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    pre = 'am29540_clk_setup' if clocked else 'am29540'
    lt = setup_latch(p, pre + ('_register' if clocked else '_length_latch'), 4, clocked)
    kw = {'CP': 'CP'} if clocked else {}
    t.sub(lt, SEL_n='TSEL_n', STRB_n='TSTRB_n', D='TL', Q='tlq', **kw)
    ty = setup_latch(p, 'am29540_clk_setup_register_w3' if clocked else 'am29540_type_latch', 3,
                     clocked)
    t.sub(ty, SEL_n='SEL_n', STRB_n='STRB_n', D=t.join(['DIT', 'PSD_n', 'RADIX4'], [1, 1, 1]),
          Q='tyq', **kw)
    rx, psd, dit = t.bit('tyq', 3, 2), t.bit('tyq', 3, 1), t.bit('tyq', 3, 0)
    t.sub(geometry(p), TL='tlq', RADIX4=rx, LG='lg', S_M1='s_m1', NB_M1='nb_m1')
    t.sub(counter(p), CP='CP', I='I', S_M1='s_m1', NB_M1='nb_m1', P='p', B='b', ITCOMP='ITCOMP',
          FFTCOMP='FFTCOMP', ODD='col_odd')
    as_hi = t.bits('AS', 4, [(2, 3)])[0]
    t.sub(offsets(p), CP='CP', I='I', AS_HI=as_hi, PORT=t.mux('A_oe', ['A_in', 'A_out'], width=16),
          OFFC='offc', OFFR='offr')
    t.sub(data_address(p), AS=t.bits('AS', 4, [(0, 2)])[0], RADIX4=rx, PSD_n=psd, LG='lg', P='p',
          B='b', OFFC='offc', ADDR='data', G='g', J='j', KS='ks')
    t.sub(coefficient_address(p, digit_reverse(p)), AS=t.bits('AS', 4, [(0, 1)])[0], RADIX4=rx,
          PSD_n=psd, DIT=dit, LG='lg', S_M1='s_m1', P='p', G='g', J='j', KS='ks',
          ADDR='coef')
    t.sub(rvi_address(p), AS=t.bits('AS', 4, [(0, 1)])[0], TL='tlq', P='p', B='b', OFFR='offr',
          ADDR='rvi', KNZ='knz')
    t.sub(output_mux(p), AS_HI=as_hi, OE_n='OE_n', DATA='data', COEF='coef', RVI='rvi',
          ODD='col_odd', KNZ='knz', A_out='A_out', A_oe='A_oe', ODD_KNZ='ODD')
    return p


def vectors(cycles=3000, seed=1, clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, clocked)
    m = model.Am29540(clocked)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    strobes = dict(TSEL_n=1, TSTRB_n=1, SEL_n=1, STRB_n=1)
    prev = dict.fromkeys(model.FIELDS, 0)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        if not clocked:
            v.row(dict(prev, CP=0, **strobes))
            v.row(dict(s, CP=0, **strobes))
            prev = s
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


def run(name='am29540', clocked=False, root=None):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = root or os.path.join(HERE, '..')
    return circ.main(lambda: build(name, clocked), os.path.join(root, 'logisim', name + '.circ'),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(cycles, seed, clocked))


if __name__ == '__main__':
    sys.exit(run())
