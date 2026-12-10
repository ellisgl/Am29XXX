#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2901, gate level (logisim/am2901.circ).

One subcircuit per RTL module (rtl/am2901_<unit>.v), each built from gates,
multiplexers and registers; the pins are the RTL's ports. The test runs
random microinstructions against the reference model (tools/am2901_model.py)
in Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am2901_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2901_model as model  # noqa: E402


def decode(p):
    c = p.circuit('am2901_decode', 'decode')
    c.input('DEST', 3)
    for o in ('RAM_WE', 'SHIFT_DN', 'SHIFT_UP', 'Q_LOAD_F', 'Q_SHIFT', 'Y_SEL_A'):
        c.output(o)
    d0, d1, d2 = c.split('DEST', 3)
    c.NOT(d0, out='n0'), c.NOT(d1, out='n1'), c.NOT(d2, out='n2')
    c.expr('%s | %s' % (d2, d1), out='RAM_WE')
    c.expr('%s & n1' % d2, out='SHIFT_DN')
    c.expr('%s & %s' % (d2, d1), out='SHIFT_UP')
    c.expr('n2 & n1 & n0', out='Q_LOAD_F')
    c.expr('%s & n0' % d2, out='Q_SHIFT')
    c.expr('n2 & %s & n0' % d1, out='Y_SEL_A')
    return c


def ram(p):
    """16 x 4 two-port register file: 16 registers, a write decoder on B,
    two 16-to-1 read multiplexers (A and B)."""
    c = p.circuit('am2901_ram', 'ram 16 x 4')
    c.input('CP'), c.input('WE'), c.input('A', 4), c.input('B', 4), c.input('DIN', 4)
    c.output('AOUT', 4), c.output('BOUT', 4)
    dec = {'out%d' % k: 'wsel%d' % k for k in range(16)}
    c.add('Decoder', [('select', 4)], sel='B', **dec)
    words = []
    for k in range(16):
        en = c.AND('WE', 'wsel%d' % k, out='we%d' % k)
        words.append('r%d' % k)
        c.add('Register', [('width', 4)], label='R%d' % k, q='r%d' % k, d='DIN', clk='CP', en=en)
    c.mux('A', words, out='AOUT', width=4, selw=4)
    c.mux('B', words, out='BOUT', width=4, selw=4)
    return c


def ram_shift(p):
    c = p.circuit('am2901_ram_shift', 'ram_shift')
    for n in ('F',):
        c.input(n, 4)
    for n in ('SHIFT_DN', 'SHIFT_UP', 'RAM0_in', 'RAM3_in'):
        c.input(n)
    c.output('DOUT', 4)
    for n in ('RAM0_out', 'RAM0_oe', 'RAM3_out', 'RAM3_oe'):
        c.output(n)
    f = c.split('F', 4)
    down = c.join([f[1], f[2], f[3], 'RAM3_in'], [1, 1, 1, 1])
    up = c.join(['RAM0_in', f[0], f[1], f[2]], [1, 1, 1, 1])
    sel = c.join(['SHIFT_DN', 'SHIFT_UP'], [1, 1])
    c.mux(sel, ['F', down, up, 'F'], out='DOUT', width=4)
    c.add('Buffer', out='RAM0_out', **{'in': f[0]})
    c.add('Buffer', out='RAM3_out', **{'in': f[3]})
    c.add('Buffer', out='RAM0_oe', **{'in': 'SHIFT_DN'})
    c.add('Buffer', out='RAM3_oe', **{'in': 'SHIFT_UP'})
    return c


def q_shift(p):
    c = p.circuit('am2901_q_shift', 'q_shift')
    c.input('F', 4), c.input('Q', 4)
    for n in ('Q_LOAD_F', 'Q_SHIFT', 'SHIFT_DN', 'SHIFT_UP', 'Q0_in', 'Q3_in'):
        c.input(n)
    c.output('QNEXT', 4)
    for n in ('Q0_out', 'Q0_oe', 'Q3_out', 'Q3_oe'):
        c.output(n)
    q = c.split('Q', 4)
    down = c.join([q[1], q[2], q[3], 'Q3_in'], [1, 1, 1, 1])
    up = c.join(['Q0_in', q[0], q[1], q[2]], [1, 1, 1, 1])
    sd = c.expr('Q_SHIFT & SHIFT_DN')
    su = c.expr('Q_SHIFT & SHIFT_UP')
    shifted = c.mux(c.join([sd, su], [1, 1]), ['Q', down, up, 'Q'], width=4)
    c.mux('Q_LOAD_F', [shifted, 'F'], out='QNEXT', width=4)
    c.add('Buffer', out='Q0_out', **{'in': q[0]})
    c.add('Buffer', out='Q3_out', **{'in': q[3]})
    c.add('Buffer', out='Q0_oe', **{'in': 'SHIFT_DN'})
    c.add('Buffer', out='Q3_oe', **{'in': 'SHIFT_UP'})
    return c


def q_register(p):
    c = p.circuit('am2901_q_register', 'q_register')
    c.input('CP'), c.input('D', 4), c.output('Q', 4)
    c.add('Register', [('width', 4)], label='Q', q='Q', d='D', clk='CP')
    return c


def source_sel(p):
    """R: A, 0 or D; S: Q, B, A or 0, from I2-I0."""
    c = p.circuit('am2901_source_sel', 'source_sel')
    c.input('SRC', 3), c.input('A', 4), c.input('B', 4), c.input('D', 4), c.input('Q', 4)
    c.output('R', 4), c.output('S', 4)
    z = c.const(0, 4)
    # Source table (AQ AB ZQ ZB ZA DA DQ DZ) as two 8-way multiplexers.
    c.mux('SRC', ['A', 'A', z, z, z, 'D', 'D', 'D'], out='R', width=4)
    c.mux('SRC', ['Q', 'B', 'Q', 'B', 'A', 'A', 'Q', z], out='S', width=4)
    return c


def alu(p):
    """The ALU of Figure 9: operand complement, generate/propagate, carry
    look-ahead, and the function and flag multiplexers."""
    c = p.circuit('am2901_alu', 'alu')
    c.input('FN', 3), c.input('R', 4), c.input('S', 4), c.input('CN')
    c.output('F', 4)
    for n in ('CN4', 'OVR', 'P_n', 'G_n'):
        c.output(n)
    f0, f1, f2 = c.split('FN', 3)
    nf0, nf1, nf2 = c.NOT(f0), c.NOT(f1), c.NOT(f2)
    # SUBR (001), NOTRS (101), EXOR (110) complement R; SUBS (010) complements S.
    c.expr('(%s & %s & %s) | (%s & %s & %s) | (%s & %s & %s)'
           % (nf2, nf1, f0, f2, nf1, f0, f2, f1, nf0), out='inv_r')
    c.expr('%s & %s & %s' % (nf2, f1, nf0), out='inv_s')
    rc = c.XOR('R', c.join(['inv_r'] * 4, [1] * 4), out='rc', width=4)
    sc = c.XOR('S', c.join(['inv_s'] * 4, [1] * 4), out='sc', width=4)
    c.OR(rc, sc, out='pv', width=4)
    c.AND(rc, sc, out='gv', width=4)
    p_ = c.split('pv', 4)
    g_ = c.split('gv', 4)
    for k in range(4):
        c.rename(p_[k], 'p%d' % k)
        c.rename(g_[k], 'g%d' % k)
    c.expr('p0 & p1 & p2 & p3', out='all_p')
    c.expr('g0 | g1 | g2 | g3', out='any_g')
    c.expr('g3 | p3&g2 | p3&p2&g1 | p3&p2&p1&g0', out='gen')
    c.expr('gen | all_p&CN', out='c4')
    c.expr('g2 | p2&g1 | p2&p1&g0 | p2&p1&p0&CN', out='c3')
    c.expr('g1 | p1&g0 | p1&p0&CN', out='c2')
    c.expr('g0 | p0&CN', out='c1')
    for k in range(4):
        c.NOT('p%d' % k, out='np%d' % k)
        c.NOT('g%d' % k, out='ng%d' % k)
    c.expr('np2 | ng2&np1 | ng2&ng1&np0 | ng2&ng1&ng0&CN', out='x2')
    c.expr('np3 | ng3&np2 | ng3&ng2&np1 | ng3&ng2&ng1&np0 | ng3&ng2&ng1&ng0&CN', out='x3')
    # F for each class of function
    carries = c.join(['CN', 'c1', 'c2', 'c3'], [1] * 4)
    f_arith = c.XOR(rc, sc, carries, width=4)
    f_or = c.OR('R', 'S', width=4)
    f_and = 'gv'
    f_xnor = c.XNOR(rc, sc, width=4)
    c.mux('FN', [f_arith, f_arith, f_arith, f_or, f_and, f_and, f_xnor, f_xnor],
          out='F', width=4)
    # Flags per class: arithmetic, OR, AND/NOTRS, EXOR/EXNOR
    nall_p = c.NOT('all_p')
    nany_g = c.NOT('any_g')
    zero = c.const(0)
    pa = nall_p
    ga = c.NOT('gen')
    p_x = 'any_g'
    g_x = c.expr('g3 | p3&g2 | p3&p2&g1 | all_p')
    cn4_x = c.expr('~(g3 | p3&g2 | p3&p2&g1 | all_p & (g0 | ~CN))')
    or_c = c.expr('%s | CN' % nall_p)
    and_c = c.expr('any_g | CN')
    c.mux('FN', [pa, pa, pa, zero, zero, zero, p_x, p_x], out='P_n')
    c.mux('FN', [ga, ga, ga, 'all_p', nany_g, nany_g, g_x, g_x], out='G_n')
    c.mux('FN', ['c4', 'c4', 'c4', or_c, and_c, and_c, cn4_x, cn4_x], out='CN4')
    ovr_a = c.XOR('c3', 'c4')
    ovr_x = c.XOR('x2', 'x3')
    c.mux('FN', [ovr_a, ovr_a, ovr_a, or_c, and_c, and_c, ovr_x, ovr_x], out='OVR')
    return c


def out_sel(p):
    c = p.circuit('am2901_out_sel', 'out_sel')
    c.input('A', 4), c.input('F', 4), c.input('Y_SEL_A'), c.input('OE_n')
    c.output('Y', 4), c.output('Y_OE'), c.output('F3'), c.output('F_ZERO')
    c.mux('Y_SEL_A', ['F', 'A'], out='Y', width=4)
    c.NOT('OE_n', out='Y_OE')
    f = c.split('F', 4)
    c.add('Buffer', out='F3', **{'in': f[3]})
    c.NOR(*f, out='F_ZERO')
    return c


PINS_IN = [('CP', 1), ('I', 9), ('A', 4), ('B', 4), ('D', 4), ('CN', 1), ('OE_n', 1),
           ('RAM0_in', 1), ('RAM3_in', 1), ('Q0_in', 1), ('Q3_in', 1)]
PINS_OUT = [('Y', 4), ('Y_OE', 1), ('F3', 1), ('F_ZERO', 1), ('CN4', 1), ('OVR', 1),
            ('P_n', 1), ('G_n', 1), ('RAM0_out', 1), ('RAM0_oe', 1), ('RAM3_out', 1),
            ('RAM3_oe', 1), ('Q0_out', 1), ('Q0_oe', 1), ('Q3_out', 1), ('Q3_oe', 1)]


def build():
    p = circ.Project('am2901')
    top = p.circuit('am2901', 'Am2901')
    subs = dict(dec=decode(p), ram=ram(p), rsh=ram_shift(p), qsh=q_shift(p),
                qreg=q_register(p), src=source_sel(p), alu=alu(p), out=out_sel(p))
    # The top circuit is listed first in the file.
    p.circuits.remove(top)
    p.circuits.insert(0, top)
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    src, fn, dest = top.bits('I', 9, [(0, 2), (3, 5), (6, 8)])
    top.sub(subs['dec'], DEST=dest, RAM_WE='ram_we', SHIFT_DN='shift_dn', SHIFT_UP='shift_up',
            Q_LOAD_F='q_load_f', Q_SHIFT='q_shift', Y_SEL_A='y_sel_a')
    top.sub(subs['ram'], CP='CP', WE='ram_we', A='A', B='B', DIN='ram_d', AOUT='a_q', BOUT='b_q')
    top.sub(subs['rsh'], F='f', SHIFT_DN='shift_dn', SHIFT_UP='shift_up', RAM0_in='RAM0_in',
            RAM3_in='RAM3_in', DOUT='ram_d', RAM0_out='RAM0_out', RAM0_oe='RAM0_oe',
            RAM3_out='RAM3_out', RAM3_oe='RAM3_oe')
    top.sub(subs['qsh'], F='f', Q='q', Q_LOAD_F='q_load_f', Q_SHIFT='q_shift',
            SHIFT_DN='shift_dn', SHIFT_UP='shift_up', Q0_in='Q0_in', Q3_in='Q3_in',
            QNEXT='q_next', Q0_out='Q0_out', Q0_oe='Q0_oe', Q3_out='Q3_out', Q3_oe='Q3_oe')
    top.sub(subs['qreg'], CP='CP', D='q_next', Q='q')
    top.sub(subs['src'], SRC=src, A='a_q', B='b_q', D='D', Q='q', R='r', S='s')
    top.sub(subs['alu'], FN=fn, R='r', S='s', CN='CN', F='f', CN4='CN4', OVR='OVR',
            P_n='P_n', G_n='G_n')
    top.sub(subs['out'], A='a_q', F='f', Y_SEL_A='y_sel_a', OE_n='OE_n', Y='Y', Y_OE='Y_OE',
            F3='F3', F_ZERO='F_ZERO')
    return p


def vectors(cycles=3000, seed=1):
    rng = random.Random(seed)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    lines = [model.stim_line(rng) for _ in range(cycles)]
    for line, exp in model.run_slice(lines):
        i, a, b, d, cn, oe_n, r0, r3, q0, q3 = [int(x, 16) for x in line.split()]
        ins = dict(I=i, A=a, B=b, D=d, CN=cn, OE_n=oe_n, RAM0_in=r0, RAM3_in=r3,
                   Q0_in=q0, Q3_in=q3)
        outs = dict(zip(model.TRACE_KEYS, exp))
        v.row(dict(ins, CP=0, **outs))     # before the edge: check the outputs
        v.row(dict(ins, CP=1))             # rising edge: RAM and Q load
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2901.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
