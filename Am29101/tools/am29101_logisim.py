#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29101, block level
(logisim/am29101.circ).

One subcircuit per RTL module (rtl/am29101_<unit>.v), from registers,
multiplexers, adders and gates; the pins are the RTL's ports. The test runs
random microinstructions against the reference model
(tools/am29101_model.py) in Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am29101_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29101_model as model  # noqa: E402

W = 16


def decode(p):
    c = p.circuit('am29101_decode', 'decode')
    c.input('DEST', 3)
    for o in ('RAM_WE', 'SHIFT_DN', 'SHIFT_UP', 'Q_LOAD_F', 'Q_SHIFT', 'Y_SEL_A'):
        c.output(o)
    c.add('Decoder', [('select', 3)], sel='DEST',
          **{'out%d' % k: 'd%d' % k for k in range(8) if k != 1})      # 1: NOP
    c.OR('d2', 'd3', 'd4', 'd5', 'd6', 'd7', out='RAM_WE')
    c.OR('d4', 'd5', out='SHIFT_DN')
    c.OR('d6', 'd7', out='SHIFT_UP')
    c.add('Buffer', out='Q_LOAD_F', **{'in': 'd0'})
    c.OR('d4', 'd6', out='Q_SHIFT')
    c.add('Buffer', out='Y_SEL_A', **{'in': 'd2'})
    return c


def ram(p):
    c = p.circuit('am29101_ram', 'ram 16 x 16')
    c.input('CP'), c.input('WE'), c.input('A', 4), c.input('B', 4), c.input('DIN', W)
    c.output('AOUT', W), c.output('BOUT', W)
    c.add('Decoder', [('select', 4)], sel='B', **{'out%d' % k: 'ws%d' % k for k in range(16)})
    words = []
    for k in range(16):
        words.append('r%d' % k)
        c.add('Register', [('width', W)], label='R%d' % k, q='r%d' % k, d='DIN', clk='CP',
              en=c.AND('WE', 'ws%d' % k))
    c.mux('A', words, out='AOUT', width=W, selw=4)
    c.mux('B', words, out='BOUT', width=W, selw=4)
    return c


def shifter(c, x, sdn, sup, lsb_in, msb_in, out):
    """sdn ? {msb_in, x[15:1]} : sup ? {x[14:0], lsb_in} : x"""
    lo15, hi15 = c.bits(x, W, [(1, W - 1)])[0], c.bits(x, W, [(0, W - 2)])[0]
    down = c.join([lo15, msb_in], [W - 1, 1])
    up = c.join([lsb_in, hi15], [1, W - 1])
    return c.mux(sdn, [c.mux(sup, [x, up], width=W), down], out=out, width=W)


def ram_shift(p):
    c = p.circuit('am29101_ram_shift', 'ram_shift')
    c.input('F', W)
    for n in ('SHIFT_DN', 'SHIFT_UP', 'RAM0_in', 'RAM15_in'):
        c.input(n)
    c.output('DOUT', W)
    for n in ('RAM0_out', 'RAM0_oe', 'RAM15_out', 'RAM15_oe'):
        c.output(n)
    shifter(c, 'F', 'SHIFT_DN', 'SHIFT_UP', 'RAM0_in', 'RAM15_in', 'DOUT')
    f0, f15 = c.bits('F', W, [(0, 0), (W - 1, W - 1)])
    c.add('Buffer', out='RAM0_out', **{'in': f0})
    c.add('Buffer', out='RAM15_out', **{'in': f15})
    c.add('Buffer', out='RAM0_oe', **{'in': 'SHIFT_DN'})
    c.add('Buffer', out='RAM15_oe', **{'in': 'SHIFT_UP'})
    return c


def q_shift(p):
    c = p.circuit('am29101_q_shift', 'q_shift')
    c.input('F', W), c.input('Q', W)
    for n in ('Q_LOAD_F', 'Q_SHIFT', 'SHIFT_DN', 'SHIFT_UP', 'Q0_in', 'Q15_in'):
        c.input(n)
    c.output('QNEXT', W)
    for n in ('Q0_out', 'Q0_oe', 'Q15_out', 'Q15_oe'):
        c.output(n)
    sh = shifter(c, 'Q', c.AND('Q_SHIFT', 'SHIFT_DN'), c.AND('Q_SHIFT', 'SHIFT_UP'), 'Q0_in',
                 'Q15_in', 'QSH')
    c.mux('Q_LOAD_F', [sh, 'F'], out='QNEXT', width=W)
    q0, q15 = c.bits('Q', W, [(0, 0), (W - 1, W - 1)])
    c.add('Buffer', out='Q0_out', **{'in': q0})
    c.add('Buffer', out='Q15_out', **{'in': q15})
    c.add('Buffer', out='Q0_oe', **{'in': 'SHIFT_DN'})
    c.add('Buffer', out='Q15_oe', **{'in': 'SHIFT_UP'})
    return c


def q_register(p):
    c = p.circuit('am29101_q_register', 'q_register')
    c.input('CP'), c.input('D', W), c.output('Q', W)
    c.add('Register', [('width', W)], label='Q', q='Q', d='D', clk='CP')
    return c


def source_sel(p):
    c = p.circuit('am29101_source_sel', 'source_sel')
    c.input('SRC', 3), c.input('A', W), c.input('B', W), c.input('D', W), c.input('Q', W)
    c.output('R', W), c.output('S', W)
    z = c.const(0, W)
    c.mux('SRC', ['A', 'A', z, z, z, 'D', 'D', 'D'], out='R', width=W)
    c.mux('SRC', ['Q', 'B', 'Q', 'B', 'A', 'A', 'Q', z], out='S', width=W)
    return c


def alu(p):
    c = p.circuit('am29101_alu', 'alu')
    c.input('FN', 3), c.input('R', W), c.input('S', W), c.input('CN')
    c.output('F', W)
    for n in ('CN16', 'OVR', 'P_n', 'G_n'):
        c.output(n)
    c.add('Decoder', [('select', 3)], sel='FN', **{'out%d' % k: 'op%d' % k for k in (1, 2)})
    ones = c.const(0xFFFF, W)
    rc = c.mux('op1', ['R', c.XOR('R', ones, width=W)], out='RC', width=W)     # SUBR
    sc = c.mux('op2', ['S', c.XOR('S', ones, width=W)], out='SC', width=W)     # SUBS
    c.add('Adder', [('width', W)], a=rc, b=sc, cin='CN', out='SUM', cout='C16')
    c.add('Adder', [('width', W)], a=rc, b=sc, cin=c.const(0), cout='GEN')    # carry only
    s15, r15, k15 = (c.bits(x, W, [(W - 1, W - 1)])[0] for x in ('SUM', rc, sc))
    c15 = c.XOR(s15, r15, k15, out='C15')                      # carry into bit 15
    nr = c.NOT('R', width=W)
    c.mux('FN', ['SUM', 'SUM', 'SUM', c.OR('R', 'S', width=W), c.AND('R', 'S', width=W),
                 c.AND(nr, 'S', width=W), c.XOR('R', 'S', width=W), c.XNOR('R', 'S', width=W)],
          out='F', width=W)
    arith = c.NOT(c.bits('FN', 3, [(2, 2)])[0])
    arith = c.AND(arith, c.NAND(*c.bits('FN', 3, [(0, 0), (1, 1)])), out='ARITH')  # FN 0-2
    c.AND('ARITH', 'C16', out='CN16')
    c.AND('ARITH', c.XOR('C16', c15), out='OVR')
    c.NAND('ARITH', c.AND(*c.split(c.OR(rc, sc, width=W), W)), out='P_n')
    c.NAND('ARITH', 'GEN', out='G_n')
    return c


def out_sel(p):
    c = p.circuit('am29101_out_sel', 'out_sel')
    c.input('A', W), c.input('F', W), c.input('Y_SEL_A'), c.input('OE_n')
    c.output('Y', W), c.output('Y_OE'), c.output('F15'), c.output('F_ZERO')
    c.mux('Y_SEL_A', ['F', 'A'], out='Y', width=W)
    c.NOT('OE_n', out='Y_OE')
    c.add('Buffer', out='F15', **{'in': c.bits('F', W, [(W - 1, W - 1)])[0]})
    c.add('Comparator', [('width', W), ('mode', 'unsigned')], a='F', b=c.const(0, W),
          eq='F_ZERO')
    return c


PINS_IN = [('CP', 1), ('I', 9), ('A', 4), ('B', 4), ('D', W), ('CN', 1), ('OE_n', 1),
           ('RAM0_in', 1), ('RAM15_in', 1), ('Q0_in', 1), ('Q15_in', 1)]
PINS_OUT = [('Y', W), ('Y_OE', 1), ('F15', 1), ('F_ZERO', 1), ('CN16', 1), ('OVR', 1),
            ('P_n', 1), ('G_n', 1), ('RAM0_out', 1), ('RAM0_oe', 1), ('RAM15_out', 1),
            ('RAM15_oe', 1), ('Q0_out', 1), ('Q0_oe', 1), ('Q15_out', 1), ('Q15_oe', 1)]
# model key -> pin
OUTKEYS = dict(Y='Y', Y_OE='Y_OE', Fmsb='F15', F_ZERO='F_ZERO', CNout='CN16', OVR='OVR',
               P_n='P_n', G_n='G_n', RAM0_out='RAM0_out', RAM0_oe='RAM0_oe',
               RAMmsb_out='RAM15_out', RAMmsb_oe='RAM15_oe', Q0_out='Q0_out', Q0_oe='Q0_oe',
               Qmsb_out='Q15_out', Qmsb_oe='Q15_oe')


def build():
    p = circ.Project('am29101')
    t = p.circuit('am29101', 'Am29101')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    src, fn, dest = t.bits('I', 9, [(0, 2), (3, 5), (6, 8)])
    t.sub(decode(p), DEST=dest, RAM_WE='ram_we', SHIFT_DN='shift_dn', SHIFT_UP='shift_up',
          Q_LOAD_F='q_load_f', Q_SHIFT='q_shift', Y_SEL_A='y_sel_a')
    t.sub(ram(p), CP='CP', WE='ram_we', A='A', B='B', DIN='ram_d', AOUT='a_q', BOUT='b_q')
    t.sub(ram_shift(p), F='f', SHIFT_DN='shift_dn', SHIFT_UP='shift_up', RAM0_in='RAM0_in',
          RAM15_in='RAM15_in', DOUT='ram_d', RAM0_out='RAM0_out', RAM0_oe='RAM0_oe',
          RAM15_out='RAM15_out', RAM15_oe='RAM15_oe')
    t.sub(q_shift(p), F='f', Q='q', Q_LOAD_F='q_load_f', Q_SHIFT='q_shift',
          SHIFT_DN='shift_dn', SHIFT_UP='shift_up', Q0_in='Q0_in', Q15_in='Q15_in',
          QNEXT='q_next', Q0_out='Q0_out', Q0_oe='Q0_oe', Q15_out='Q15_out', Q15_oe='Q15_oe')
    t.sub(q_register(p), CP='CP', D='q_next', Q='q')
    t.sub(source_sel(p), SRC=src, A='a_q', B='b_q', D='D', Q='q', R='r', S='s')
    t.sub(alu(p), FN=fn, R='r', S='s', CN='CN', F='f', CN16='CN16', OVR='OVR', P_n='P_n',
          G_n='G_n')
    t.sub(out_sel(p), A='a_q', F='f', Y_SEL_A='y_sel_a', OE_n='OE_n', Y='Y', Y_OE='Y_OE',
          F15='F15', F_ZERO='F_ZERO')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, W)
    sl = model.Slice(W)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    names = ('I', 'A', 'B', 'D', 'CN', 'OE_n', 'RAM0_in', 'RAM15_in', 'Q0_in', 'Q15_in')
    for line in buf.getvalue().split('\n')[:-1]:
        vals = [int(x, 16) for x in line.split()]
        o = sl.step(*vals)
        ins = dict(zip(names, vals))
        v.row(dict(ins, CP=0, **{pin: o[k] for k, pin in OUTKEYS.items()}))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29101.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
