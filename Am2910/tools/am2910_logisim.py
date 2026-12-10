#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2910A, gate level (logisim/am2910.circ).

One subcircuit per RTL module (rtl/am2910_<unit>.v). The instruction PLA is a
ROM, as the PLA is a programmed table in the chip; its contents are generated
here from the same case table as rtl/am2910_pla.v. The rest is registers,
multiplexers, adders and gates. The stack is 9 deep (the Am2910A).

The test runs the reference model's random microprograms
(tools/am2910_model.py gen) in Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am2910_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2910_model as model  # noqa: E402

DEPTH = 9
Y_UPC, Y_R, Y_F, Y_D, Y_ZERO = range(5)
S_HOLD, S_PUSH, S_POP, S_CLEAR = range(4)
R_HOLD, R_DEC, R_LOAD = range(3)
E_PL, E_MAP, E_VECT = range(3)


def pla_word(i, passed, rz, rld_n):
    """rtl/am2910_pla.v, one input combination -> {EN, RC, STK, YSEL}."""
    ysel, stk, rc, en = Y_UPC, S_HOLD, R_HOLD, E_PL
    if i == 0:
        ysel, stk = Y_ZERO, S_CLEAR
    elif i == 1:
        if passed:
            ysel, stk = Y_D, S_PUSH
    elif i == 2:
        ysel, en = Y_D, E_MAP
    elif i == 3:
        if passed:
            ysel = Y_D
    elif i == 4:
        stk = S_PUSH
        if passed:
            rc = R_LOAD
    elif i == 5:
        ysel, stk = (Y_D if passed else Y_R), S_PUSH
    elif i == 6:
        en = E_VECT
        if passed:
            ysel = Y_D
    elif i == 7:
        ysel = Y_D if passed else Y_R
    elif i == 8:
        if rz:
            stk = S_POP
        else:
            ysel, rc = Y_F, R_DEC
    elif i == 9:
        if not rz:
            ysel, rc = Y_D, R_DEC
    elif i == 10:
        if passed:
            ysel, stk = Y_F, S_POP
    elif i == 11:
        if passed:
            ysel, stk = Y_D, S_POP
    elif i == 12:
        rc = R_LOAD
    elif i == 13:
        if passed:
            stk = S_POP
        else:
            ysel = Y_F
    elif i == 15:
        if passed:
            stk = S_POP
        elif rz:
            ysel, stk = Y_D, S_POP
        else:
            ysel = Y_F
        if not rz:
            rc = R_DEC
    if not rld_n:
        rc = R_LOAD
    return ysel | stk << 3 | rc << 5 | en << 7


def pla_table():
    """ROM address {RLD_n, RZ, PASS, I[3:0]}."""
    return [pla_word(a & 15, a >> 4 & 1, a >> 5 & 1, a >> 6 & 1) for a in range(128)]


def pla(p):
    c = p.circuit('am2910_pla', 'pla')
    c.input('I', 4), c.input('CC_n'), c.input('CCEN_n'), c.input('RLD_n'), c.input('RZ')
    c.output('YSEL', 3), c.output('STK', 2), c.output('RC', 2)
    c.output('PL_n'), c.output('MAP_n'), c.output('VECT_n')
    c.expr('CCEN_n | ~CC_n', out='PASS')
    addr = c.join(['I', 'PASS', 'RZ', 'RLD_n'], [4, 1, 1, 1])
    c.rom(addr, 'word', 7, 9, pla_table(), label='PLA')
    ysel, stk, rc, en = c.bits('word', 9, [(0, 2), (3, 4), (5, 6), (7, 8)])
    c.add('Buffer', [('width', 3)], out='YSEL', **{'in': ysel})
    c.add('Buffer', [('width', 2)], out='STK', **{'in': stk})
    c.add('Buffer', [('width', 2)], out='RC', **{'in': rc})
    e0, e1 = c.split(en, 2)
    c.expr('%s | %s' % (e0, e1), out='PL_n')
    c.expr('~%s | %s' % (e0, e1), out='MAP_n')
    c.expr('%s | ~%s' % (e0, e1), out='VECT_n')
    return c


def register_counter(p):
    c = p.circuit('am2910_register_counter', 'register_counter')
    c.input('CP'), c.input('RC', 2), c.input('D', 12), c.output('R', 12)
    dec = c.tmp('dec')
    c.add('Subtractor', [('width', 12)], a='R', b=c.const(1, 12), out=dec)
    nxt = c.mux('RC', ['R', dec, 'D', 'R'], width=12)
    c.add('Register', [('width', 12)], label='R', q='R', d=nxt, clk='CP')
    return c


def zero_detector(p):
    c = p.circuit('am2910_zero_detector', 'zero_detector')
    c.input('R', 12), c.output('RZ')
    c.add('Comparator', [('width', 12), ('mode', 'unsigned')], a='R', b=c.const(0, 12), eq='RZ')
    return c


def stack_pointer(p):
    c = p.circuit('am2910_stack_pointer', 'stack_pointer')
    c.input('CP'), c.input('STK', 2), c.output('SP', 4), c.output('FULL')
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='SP', b=c.const(DEPTH, 4),
          eq='FULL')
    up, dn, empty = c.tmp('up'), c.tmp('dn'), c.tmp('empty')
    c.add('Adder', [('width', 4)], a='SP', b=c.const(1, 4), out=up)
    c.add('Subtractor', [('width', 4)], a='SP', b=c.const(1, 4), out=dn)
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='SP', b=c.const(0, 4), eq=empty)
    push = c.mux('FULL', [up, 'SP'], width=4)          # full: SP stays
    pop = c.mux(empty, [dn, 'SP'], width=4)            # empty: SP stays
    nxt = c.mux('STK', ['SP', push, pop, c.const(0, 4)], width=4)
    c.add('Register', [('width', 4)], label='SP', q='SP', d=nxt, clk='CP')
    return c


def stack(p):
    """9 x 12 stack file: write at SP (at the top word when full), read
    SP - 1 (word 0 when empty)."""
    c = p.circuit('am2910_stack', 'stack 9 x 12')
    c.input('CP'), c.input('PUSH'), c.input('FULL'), c.input('SP', 4), c.input('DIN', 12)
    c.output('F', 12)
    wa = c.mux('FULL', ['SP', c.const(DEPTH - 1, 4)], width=4)
    c.add('Decoder', [('select', 4)], sel=wa,
          **{'out%d' % k: 'ws%d' % k for k in range(DEPTH)})
    words = []
    for k in range(DEPTH):
        words.append('m%d' % k)
        c.add('Register', [('width', 12)], label='S%d' % k, q='m%d' % k, d='DIN', clk='CP',
              en=c.AND('PUSH', 'ws%d' % k))
    dn, empty = c.tmp('dn'), c.tmp('empty')
    c.add('Subtractor', [('width', 4)], a='SP', b=c.const(1, 4), out=dn)
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='SP', b=c.const(0, 4), eq=empty)
    ra = c.mux(empty, [dn, c.const(0, 4)], width=4)
    c.mux(ra, words + ['m0'] * (16 - DEPTH), out='F', width=12)
    return c


def mux(p):
    c = p.circuit('am2910_mux', 'mux')
    c.input('YSEL', 3)
    for n in ('UPC', 'R', 'F', 'D'):
        c.input(n, 12)
    c.output('Y', 12)
    c.mux('YSEL', ['UPC', 'R', 'F', 'D', c.const(0, 12), 'UPC', 'UPC', 'UPC'], out='Y', width=12)
    return c


def incrementer(p):
    c = p.circuit('am2910_incrementer', 'incrementer')
    c.input('Y', 12), c.input('CI'), c.output('INC', 12)
    c.add('Adder', [('width', 12)], a='Y', b=c.const(0, 12), cin='CI', out='INC')
    return c


def upc(p):
    c = p.circuit('am2910_upc', 'upc')
    c.input('CP'), c.input('D', 12), c.output('Q', 12)
    c.add('Register', [('width', 12)], label='uPC', q='Q', d='D', clk='CP')
    return c


PINS_IN = [('CP', 1), ('I', 4), ('CC_n', 1), ('CCEN_n', 1), ('RLD_n', 1), ('CI', 1),
           ('OE_n', 1), ('D', 12)]
PINS_OUT = [('Y', 12), ('Y_OE', 1), ('FULL_n', 1), ('PL_n', 1), ('MAP_n', 1), ('VECT_n', 1)]


def build():
    p = circ.Project('am2910')
    top = p.circuit('am2910', 'Am2910A')
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    top.sub(pla(p), I='I', CC_n='CC_n', CCEN_n='CCEN_n', RLD_n='RLD_n', RZ='rz',
            YSEL='ysel', STK='stk', RC='rc', PL_n='PL_n', MAP_n='MAP_n', VECT_n='VECT_n')
    top.sub(register_counter(p), CP='CP', RC='rc', D='D', R='r')
    top.sub(zero_detector(p), R='r', RZ='rz')
    top.sub(stack_pointer(p), CP='CP', STK='stk', SP='sp', FULL='full')
    s0, s1 = top.split('stk', 2)
    top.sub(stack(p), CP='CP', PUSH=top.expr('%s & ~%s' % (s0, s1)), FULL='full', SP='sp',
            DIN='upc', F='f')
    top.sub(mux(p), YSEL='ysel', UPC='upc', R='r', F='f', D='D', Y='Y')
    top.sub(incrementer(p), Y='Y', CI='CI', INC='inc')
    top.sub(upc(p), CP='CP', D='inc', Q='upc')
    top.NOT('OE_n', out='Y_OE')
    top.NOT('full', out='FULL_n')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line, exp in model.run(buf.getvalue().split('\n')[:-1], DEPTH):
        i, cc_n, ccen_n, rld_n, ci, oe_n, d = [int(x, 16) for x in line.split()]
        ins = dict(I=i, CC_n=cc_n, CCEN_n=ccen_n, RLD_n=rld_n, CI=ci, OE_n=oe_n, D=d)
        outs = dict(zip(('Y', 'Y_OE', 'FULL_n', 'PL_n', 'MAP_n', 'VECT_n'), exp))
        v.row(dict(ins, CP=0, **outs))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2910.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
