#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29323, block level
(logisim/am29323.circ).

One subcircuit per RTL module (rtl/am29323_<unit>.v). Logisim buses are at
most 64 bits wide, so the 67-bit product register, shifter and adder carry
the product in a 64-bit low part and a 3-bit high part, with the carries
chained. The multiplier array is Logisim's 32 x 32 unsigned multiplier with
the two's-complement correction for signed operands (the high word less Y
when X is signed and negative, less X when Y is).

The test runs the reference model's random stimulus
(tools/am29323_model.py), outputs checked before each rising CLK edge as in
tb/tb_am29323.v; the bus inputs (P_in, PP_in, PRERR_in) carry what the
model puts on the bus (this part's outputs, with injected faults, or
another driver's).

Usage: LOGISIM_JAR=... am29323_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29323_model as model  # noqa: E402

M32 = 0xFFFFFFFF


def parity_check(p):
    c = p.circuit('am29323_parity_check', 'parity_check')
    c.input('D', 32), c.input('P', 4), c.output('ERR')
    d, pp = c.split('D', 32), c.split('P', 4)
    c.OR(*[c.XOR(*(d[8 * i:8 * i + 8] + [pp[i]])) for i in range(4)], out='ERR')
    return c


def parity_gen(p):
    c = p.circuit('am29323_parity_gen', 'parity_gen')
    c.input('D', 32), c.output('PP', 4)
    d = c.split('D', 32)
    c.join([c.XOR(*d[8 * i:8 * i + 8]) for i in range(4)], [1] * 4, out='PP')
    return c


def register(p, w):
    c = p.circuit('am29323_register%d' % w, 'register %d' % w)
    c.input('CLK'), c.input('EN_n'), c.input('D', w), c.output('Q', w)
    c.add('Register', [('width', w)], label='R', q='Q', d='D', clk='CLK', en=c.NOT('EN_n'))
    return c


def instruction_register(p):
    c = p.circuit('am29323_instruction_register', 'instruction_register')
    c.input('CLK'), c.input('ENI_n'), c.input('FTI'), c.input('D', 7), c.output('Q', 7)
    c.add('Register', [('width', 7)], label='IR', q='R', d='D', clk='CLK', en=c.NOT('ENI_n'))
    c.mux('FTI', ['R', 'D'], out='Q', width=7)
    return c


def input_mux(p):
    c = p.circuit('am29323_input_mux', 'input_mux')
    c.input('FT'), c.input('SEL'), c.input('BUS', 32), c.input('A', 32), c.input('B', 32)
    c.output('Q', 32)
    c.mux('FT', [c.mux('SEL', ['B', 'A'], width=32), 'BUS'], out='Q', width=32)
    return c


def multiplier_array(p):
    c = p.circuit('am29323_multiplier_array', 'multiplier_array')
    c.input('X', 32), c.input('Y', 32), c.input('TCX'), c.input('TCY'), c.output('P', 64)
    c.add('Multiplier', [('width', 32)], a='X', b='Y', out='LO', cout='HI')
    x31 = c.bits('X', 32, [(31, 31)])[0]
    y31 = c.bits('Y', 32, [(31, 31)])[0]
    z = c.const(0, 32)
    cx = c.mux(c.AND('TCX', x31), [z, 'Y'], width=32)      # signed X < 0: less Y * 2^32
    cy = c.mux(c.AND('TCY', y31), [z, 'X'], width=32)      # signed Y < 0: less X * 2^32
    h1 = c.tmp('h')
    c.add('Subtractor', [('width', 32)], a='HI', b=cx, out=h1)
    c.add('Subtractor', [('width', 32)], a=h1, b=cy, out='HIC')
    c.join(['LO', 'HIC'], [32, 32], out='P')
    return c


def shifter(p):
    """Q = ACC0 ? (ACC1 ? PR >>> 32 : PR) : 0, on 67 bits as (64 low, 3 high)."""
    c = p.circuit('am29323_shifter', 'shifter')
    c.input('ACC0'), c.input('ACC1'), c.input('PRL', 64), c.input('PRH', 3)
    c.output('QL', 64), c.output('QH', 3)
    s = c.bits('PRH', 3, [(2, 2)])[0]                          # PR66
    up = c.bits('PRL', 64, [(32, 63)])[0]
    shl = c.join([up, 'PRH'] + [s] * 29, [32, 3] + [1] * 29)
    shh = c.join([s] * 3, [1] * 3)
    c.mux('ACC0', [c.const(0, 64), c.mux('ACC1', ['PRL', shl], width=64)], out='QL', width=64)
    c.mux('ACC0', [c.const(0, 3), c.mux('ACC1', ['PRH', shh], width=3)], out='QH', width=3)
    return c


def adder(p):
    """S = A + sign-extended PROD + RND * 2^31, on 67 bits as (64 low, 3 high)."""
    c = p.circuit('am29323_adder', 'adder')
    c.input('AL', 64), c.input('AH', 3), c.input('PROD', 64), c.input('SIGNED'), c.input('RND')
    c.output('SL', 64), c.output('SH', 3)
    rnd = c.join([c.const(0, 31), 'RND', c.const(0, 32)], [31, 1, 32])
    s1 = c.tmp('s')
    c.add('Adder', [('width', 64)], a='AL', b='PROD', out=s1, cout='C1')
    c.add('Adder', [('width', 64)], a=s1, b=rnd, out='SL', cout='C2')
    ext = c.AND('SIGNED', c.bits('PROD', 64, [(63, 63)])[0])
    h1 = c.tmp('h')
    c.add('Adder', [('width', 3)], a='AH', b=c.join([ext] * 3, [1] * 3), cin='C1', out=h1)
    c.add('Adder', [('width', 3)], a=h1, b=c.const(0, 3), cin='C2', out='SH')
    return c


def t_mux(p):
    c = p.circuit('am29323_t_mux', 't_mux')
    c.input('TSEL'), c.input('FA'), c.input('PR', 64), c.output('Q', 32)
    w31, w0, w62, w32 = c.bits('PR', 64, [(0, 30), (0, 31), (31, 62), (32, 63)])
    c.mux(c.join(['FA', 'TSEL'], [1, 1]), [c.join([c.const(0), w31], [1, 31]), w0, w62, w32],
          out='Q', width=32)
    return c


def output_mux(p):
    c = p.circuit('am29323_output_mux', 'output_mux')
    c.input('PSEL', 2), c.input('FA'), c.input('FTP'), c.input('T', 32), c.input('PR', 64)
    c.input('SUM', 64), c.output('Q', 32), c.output('EN')
    pv = c.mux('FTP', ['PR', 'SUM'], width=64)
    w31, w0, w62, w32 = c.bits(pv, 64, [(0, 30), (0, 31), (31, 62), (32, 63)])
    lo = c.mux('FA', [c.join([c.const(0), w31], [1, 31]), w0], width=32)
    hi = c.mux('FA', [w62, w32], width=32)
    c.mux('PSEL', ['T', lo, hi, 'T'], out='Q', width=32)
    c.NAND(*c.split('PSEL', 2), out='EN')
    return c


def hard_error(p):
    c = p.circuit('am29323_hard_error', 'hard_error')
    c.input('CMP_P'), c.input('P_int', 32), c.input('P_pin', 32), c.input('PP_int', 4)
    c.input('PP_pin', 4), c.input('PRERR_int'), c.input('PRERR_pin'), c.output('HDERR')
    for n, w in (('P', 32), ('PP', 4)):
        c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=n + '_int', b=n + '_pin',
              eq=n + '_EQ')
    c.expr('CMP_P & ~(P_EQ & PP_EQ) | (PRERR_pin ^ PRERR_int)', out='HDERR')
    return c


CTRL = ['ENXA_n', 'ENXB_n', 'ENYA_n', 'ENYB_n', 'ENI_n', 'ENP_n', 'ENT_n', 'XSEL', 'YSEL',
        'TCX', 'TCY', 'ACC0', 'ACC1', 'RND', 'FTX', 'FTY', 'FTI', 'FTP', 'FA', 'TSEL', 'PSEL0',
        'PSEL1', 'OE_n', 'SLAVE']
PINS_IN = ([('CLK', 1), ('X', 32), ('Y', 32), ('PX', 4), ('PY', 4)] + [(n, 1) for n in CTRL] +
           [('P_in', 32), ('PP_in', 4), ('PRERR_in', 1)])
PINS_OUT = [('P_out', 32), ('P_oe', 1), ('PP_out', 4), ('PP_oe', 1), ('PRERR_out', 1),
            ('PRERR_oe', 1), ('HDERR', 1)]


def build():
    p = circ.Project('am29323')
    t = p.circuit('am29323', 'Am29323')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    pc = parity_check(p)
    t.sub(pc, D='X', P='PX', ERR='xerr')
    t.sub(pc, D='Y', P='PY', ERR='yerr')
    r32 = register(p, 32)
    for name, en, d in (('xa', 'ENXA_n', 'X'), ('xb', 'ENXB_n', 'X'), ('ya', 'ENYA_n', 'Y'),
                        ('yb', 'ENYB_n', 'Y')):
        t.sub(r32, CLK='CLK', EN_n=en, D=d, Q=name)
    t.sub(instruction_register(p), CLK='CLK', ENI_n='ENI_n', FTI='FTI',
          D=t.join(['XSEL', 'YSEL', 'TCX', 'TCY', 'ACC0', 'ACC1', 'RND'], [1] * 7), Q='ir')
    i_xsel, i_ysel, i_tcx, i_tcy, i_acc0, i_acc1, i_rnd = t.split('ir', 7)
    im = input_mux(p)
    t.sub(im, FT='FTX', SEL=i_xsel, BUS='X', A='xa', B='xb', Q='xm')
    t.sub(im, FT='FTY', SEL=i_ysel, BUS='Y', A='ya', B='yb', Q='ym')
    t.sub(multiplier_array(p), X='xm', Y='ym', TCX=i_tcx, TCY=i_tcy, P='prod')
    t.sub(shifter(p), ACC0=i_acc0, ACC1=i_acc1, PRL='prl', PRH='prh', QL='fbl', QH='fbh')
    t.sub(adder(p), AL='fbl', AH='fbh', PROD='prod', SIGNED=t.OR(i_tcx, i_tcy), RND=i_rnd,
          SL='suml', SH='sumh')
    t.sub(register(p, 64), CLK='CLK', EN_n='ENP_n', D='suml', Q='prl')
    t.sub(register(p, 3), CLK='CLK', EN_n='ENP_n', D='sumh', Q='prh')
    t.sub(t_mux(p), TSEL='TSEL', FA='FA', PR='prl', Q='t_in')
    t.sub(r32, CLK='CLK', EN_n='ENT_n', D='t_in', Q='t')
    t.sub(output_mux(p), PSEL=t.join(['PSEL0', 'PSEL1'], [1, 1]), FA='FA', FTP='FTP', T='t',
          PR='prl', SUM='suml', Q='P_out', EN='pen')
    t.sub(parity_gen(p), D='P_out', PP='PP_out')
    t.OR('xerr', 'yerr', out='PRERR_out')
    t.expr('pen & ~OE_n', out='p_en')
    t.sub(hard_error(p), CMP_P='p_en', P_int='P_out', P_pin='P_in', PP_int='PP_out',
          PP_pin='PP_in', PRERR_int='PRERR_out', PRERR_pin='PRERR_in', HDERR='HDERR')
    t.expr('p_en & ~SLAVE', out='P_oe')
    t.expr('p_en & ~SLAVE', out='PP_oe')
    t.NOT('SLAVE', out='PRERR_oe')
    return p


def vectors(cycles=4000, seed=1):
    stim = model.gen_stim(cycles, seed)
    chip = model.Am29323()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for s in stim:
        c = chip.internal(s)
        drive_p, drive_r = c['enabled'] and not s['SLAVE'], not s['SLAVE']
        bus = dict(P_in=(c['pval'] ^ s['PFLT']) if drive_p else s['PEXT'],
                   PP_in=(c['pp'] ^ s['PPFLT']) if drive_p else s['PPEXT'],
                   PRERR_in=(c['prerr'] ^ s['RFLT']) if drive_r else s['REXT'])
        o = chip.step(s)
        ins = dict({n: s[n] for n in ['X', 'Y', 'PX', 'PY'] + CTRL}, **bus)
        outs = {n: o[n] for n, _ in PINS_OUT}
        if (s['PSEL1'], s['PSEL0']) == (1, 1):
            del outs['P_out'], outs['PP_out']       # port disabled: value not defined
        v.row(dict(ins, CLK=0, **outs))
        v.row(dict(ins, CLK=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29323.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
