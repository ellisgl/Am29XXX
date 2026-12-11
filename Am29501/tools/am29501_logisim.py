#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29501 (logisim/am29501.circ), block level.

One subcircuit per RTL module (rtl/am29501_<unit>.v): six register-file
registers (one subcircuit, a 4-input mux and an 8-bit register), the R and S
operand muxes, the ALU (an adder for the sum and the generate carry, logic
gates, and muxes for the mode outputs) and the two port muxes. The test runs
the reference model's random stimulus (tools/am29501_model.py gen): per
line, outputs checked with CP LOW, then the rising edge.

Usage: LOGISIM_JAR=... am29501_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29501_model as model  # noqa: E402

REGS = ['A1', 'A2', 'A3', 'B1', 'B2', 'B3']


def register(p):
    c = p.circuit('am29501_register', 'register file register')
    c.input('CP'), c.input('SEL', 2), c.input('S0', 8), c.input('S1', 8), c.input('S2', 8)
    c.output('Q', 8)
    c.add('Register', [('width', 8)], label='R', q='Q',
          d=c.mux('SEL', ['S0', 'S1', 'S2', 'Q'], width=8), clk='CP')
    return c


def r_mux(p):
    c = p.circuit('am29501_r_mux', 'R operand select')
    c.input('SEL', 3)
    for r in REGS:
        c.input(r, 8)
    c.input('SEIN'), c.output('R', 8)
    c.mux('SEL', REGS + [c.join(['SEIN'] * 8, [1] * 8), c.const(0, 8)], out='R', width=8)
    return c


def s_mux(p):
    c = p.circuit('am29501_s_mux', 'S operand select')
    c.input('SEL', 3)
    for r in REGS:
        c.input(r, 8)
    c.input('MI', 8), c.input('MIO', 8), c.output('S', 8), c.output('SEOUT')
    c.mux('SEL', REGS + ['MI', 'MIO'], out='S', width=8)
    c.add('Buffer', [('width', 1)], out='SEOUT', **{'in': c.bit('S', 8, 7)})
    return c


def alu(p):
    c = p.circuit('am29501_alu', 'ALU')
    c.input('OP', 2), c.input('MODE', 2), c.input('R', 8), c.input('S', 8), c.input('CIN')
    for n in ('F', 'COUT', 'P_n', 'G_n', 'OVR', 'ZERO'):
        c.output(n, 8 if n == 'F' else 1)
    nr, ns = c.NOT('R', width=8), c.NOT('S', width=8)
    a = c.mux('OP', ['R', 'R', 'R', nr], width=8)
    b = c.mux('OP', ['S', ns, c.const(0, 8), 'S'], width=8)
    bor = c.mux('OP', [c.const(0), c.const(1), c.const(0), c.const(1)])
    c0 = c.XOR('CIN', bor)
    c.add('Adder', [('width', 8)], a=a, b=b, cin=c0, out='sum', cout='c8')
    a7, b7, s7 = c.bit(a, 8, 7), c.bit(b, 8, 7), c.bit('sum', 8, 7)
    c7 = c.XOR(s7, a7, b7)
    pc = c.AND(*c.split(c.XOR(a, b, width=8), 8))
    gc = c.AND('c8', c.NAND(pc, c0))
    p_ar = c.mux(bor, [pc, c.NOT(gc)])
    g_ar = c.mux(bor, [gc, c.NOR(gc, pc)])
    cout = c.XOR('c8', bor)
    logic = c.mux('OP', [c.XOR('R', 'S', width=8), c.AND('R', 'S', width=8), nr,
                         c.OR('R', 'S', width=8)], width=8)
    c.mux('MODE', ['sum', 'sum', 'sum', logic], out='F', width=8)
    c.mux('MODE', [cout, c.const(0), c.const(1), c.const(0)], out='COUT')
    c.mux('MODE', [c.NOT(p_ar), c.const(1), c.NOT(p_ar), c.const(1)], out='P_n')
    c.mux('MODE', [c.NOT(g_ar), c.const(1), c.const(0), c.const(1)], out='G_n')
    c.mux('MODE', [c.XOR(c7, 'c8')] * 3 + [c.const(0)], out='OVR')
    c.add('Comparator', [('width', 8), ('mode', 'unsigned')], a='F', b=c.const(0, 8), eq='ZERO')
    return c


def dio_port(p):
    c = p.circuit('am29501_dio_port', 'DIO port')
    c.input('SEL', 2), c.input('OE_n')
    for r in ('A2', 'A3', 'B2', 'B3'):
        c.input(r, 8)
    c.output('DIO_out', 8), c.output('DIO_oe')
    c.mux('SEL', ['A2', 'A3', 'B2', 'B3'], out='DIO_out', width=8)
    c.NOT('OE_n', out='DIO_oe')
    return c


def mio_port(p):
    c = p.circuit('am29501_mio_port', 'MIO port')
    c.input('SEL', 3), c.input('OE_n')
    for r in REGS:
        c.input(r, 8)
    c.input('ALU', 8), c.input('DI', 8), c.input('MIO_in', 8)
    c.output('MIO_out', 8), c.output('S_MIO', 8), c.output('MIO_oe')
    c.mux('SEL', REGS + ['ALU', 'DI'], out='MIO_out', width=8)
    drv = c.mux('SEL', REGS + ['MIO_in', 'DI'], width=8)
    c.mux('OE_n', [drv, 'MIO_in'], out='S_MIO', width=8)
    c.NOT('OE_n', out='MIO_oe')
    return c


PINS_IN = [('CP', 1), ('I', 29), ('CIN', 1), ('SEIN', 1), ('MI', 8), ('DIO_in', 8),
           ('MIO_in', 8)]
PINS_OUT = [('DIO_out', 8), ('DIO_oe', 1), ('MIO_out', 8), ('MIO_oe', 1), ('COUT', 1),
            ('P_n', 1), ('G_n', 1), ('OVR', 1), ('ZERO', 1), ('SEOUT', 1)]


def build():
    p = circ.Project('am29501')
    t = p.circuit('am29501', 'Am29501')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    i = dict(zip(['oe_d', 'oe_m', 'dsel', 'msel', 'a1', 'a2', 'a3', 'b1', 'b2', 'b3', 'mode',
                  'op', 'rsel', 'ssel'],
                 t.bits('I', 29, [(0, 0), (1, 1), (2, 3), (4, 6), (7, 8), (9, 10), (11, 12),
                                  (13, 14), (15, 16), (17, 18), (19, 20), (21, 22), (23, 25),
                                  (26, 28)])))
    regs = {r: r.lower() for r in REGS}
    di = t.mux('DIO_oe', ['DIO_in', 'DIO_out'], width=8)
    mio = t.mux('MIO_oe', ['MIO_in', 'MIO_out'], width=8)
    rg = register(p)
    src = {'A1': ('MI', di, 'b3'), 'A2': (mio, 'f', 'a1'), 'A3': ('MI', 'f', 'a2'),
           'B1': ('MI', di, 'a3'), 'B2': (mio, 'f', 'b1'), 'B3': ('MI', 'f', 'b2')}
    for r in REGS:
        s0, s1, s2 = src[r]
        t.sub(rg, CP='CP', SEL=i[r.lower()], S0=s0, S1=s1, S2=s2, Q=regs[r])
    t.sub(r_mux(p), SEL=i['rsel'], SEIN='SEIN', R='r', **regs)
    t.sub(s_mux(p), SEL=i['ssel'], MI='MI', MIO='s_mio', S='s', SEOUT='SEOUT', **regs)
    t.sub(alu(p), OP=i['op'], MODE=i['mode'], R='r', S='s', CIN='CIN', F='f', COUT='COUT',
          P_n='P_n', G_n='G_n', OVR='OVR', ZERO='ZERO')
    t.sub(dio_port(p), SEL=i['dsel'], OE_n=i['oe_d'], A2='a2', A3='a3', B2='b2', B3='b3',
          DIO_out='DIO_out', DIO_oe='DIO_oe')
    t.sub(mio_port(p), SEL=i['msel'], OE_n=i['oe_m'], ALU='f', DI=di, MIO_in='MIO_in',
          MIO_out='MIO_out', S_MIO='s_mio', MIO_oe='MIO_oe', **regs)
    return p


def vectors(cycles=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am29501()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29501.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
