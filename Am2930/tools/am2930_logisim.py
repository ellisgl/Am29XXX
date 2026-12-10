#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2930, block level (logisim/am2930.circ).

One subcircuit per RTL module (rtl/am2930_<unit>.v). The instruction decoder
is a ROM whose contents are generated from rtl/am2930_decoder.v's case
table; the 17-word stack is 17 registers with a write decoder and a read
multiplexer. The test runs the reference model's random stimulus
(tools/am2930_model.py gen) in Logisim, two vector rows per clock cycle.
../../Am2932/tools/am2932_logisim.py reuses these blocks.

Usage: LOGISIM_JAR=... am2930_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2930_model as model  # noqa: E402

DEPTH = 17
# Decoder outputs, LSB first, with their widths.
DEC = [('A_SRC', 2), ('B_D', 1), ('B_R', 1), ('ADD', 1), ('TO_PC', 1), ('INC_OK', 1),
       ('PUSH_PC', 1), ('PUSH_D', 1), ('POP', 1), ('RST_SP', 1), ('Y_OFF', 1), ('STK_EN', 1),
       ('R_LOAD', 1), ('R_SEL', 2)]


def decode(i, cc_n, ien_n, re_n):
    """rtl/am2930_decoder.v for one input combination."""
    op = 1 if (i >= 16 and cc_n) else i
    o = dict(A_SRC=1, B_D=0, B_R=0, ADD=0, TO_PC=0, INC_OK=1, PUSH_PC=0, PUSH_D=0, POP=0,
             RST_SP=0, Y_OFF=0)
    row = {
        0: dict(A_SRC=0, TO_PC=1, RST_SP=1), 2: dict(A_SRC=2), 3: dict(A_SRC=0, B_D=1),
        4: dict(A_SRC=2, B_D=1, ADD=1), 5: dict(B_D=1, ADD=1), 6: dict(B_R=1, ADD=1),
        7: dict(A_SRC=3, B_D=1, ADD=1), 9: dict(A_SRC=2, B_D=1, ADD=1), 11: dict(PUSH_PC=1),
        12: dict(PUSH_D=1), 13: dict(A_SRC=3, POP=1), 14: dict(POP=1), 15: dict(INC_OK=0),
        28: dict(A_SRC=3, TO_PC=1, POP=1), 29: dict(A_SRC=3, B_D=1, ADD=1, TO_PC=1, POP=1),
        30: dict(INC_OK=0), 31: dict(INC_OK=0, Y_OFF=1)}
    for a, b in ((16, 22), (17, 23), (18, 24), (19, 25), (20, 26), (21, 27)):
        row[a] = row[b] = {16: dict(A_SRC=2, TO_PC=1), 17: dict(A_SRC=0, B_D=1, TO_PC=1),
                           18: dict(A_SRC=0, TO_PC=1),
                           19: dict(A_SRC=2, B_D=1, ADD=1, TO_PC=1),
                           20: dict(B_D=1, ADD=1, TO_PC=1), 21: dict(B_R=1, ADD=1, TO_PC=1)}[a]
    o.update(row.get(op, {}))
    if 22 <= op <= 27:
        o['PUSH_PC'] = 1
    en = not ien_n
    o['STK_EN'] = int(en)
    o['R_SEL'] = 1 if (en and op == 8) else 2 if (en and op == 9) else 0
    o['R_LOAD'] = int((en and op in (8, 9, 10)) or not re_n)
    return o


def table():
    """ROM address {RE_n, IEN_n, CC_n, I[4:0]}."""
    t = []
    for a in range(256):
        o = decode(a & 31, a >> 5 & 1, a >> 6 & 1, a >> 7 & 1)
        word, pos = 0, 0
        for n, w in DEC:
            word |= o[n] << pos
            pos += w
        t.append(word)
    return t


def decoder(p):
    c = p.circuit('am2930_decoder', 'decoder')
    c.input('I', 5), c.input('CC_n'), c.input('IEN_n'), c.input('RE_n')
    for n, w in DEC:
        c.output(n, w)
    c.rom(c.join(['I', 'CC_n', 'IEN_n', 'RE_n'], [5, 1, 1, 1]), 'word', 8, 17, table(),
          label='DECODE')
    pos, ranges = 0, []
    for n, w in DEC:
        ranges.append((pos, pos + w - 1))
        pos += w
    for (n, w), net in zip(DEC, c.bits('word', 17, ranges)):
        c.add('Buffer', [('width', w)], out=n, **{'in': net})
    return c


def reg4(p, name, title, label):
    c = p.circuit(name, title)
    c.input('CP'), c.input('EN'), c.input('D', 4), c.output('Q', 4)
    c.add('Register', [('width', 4)], label=label, q='Q', d='D', clk='CP', en='EN')
    return c


def r_mux(p):
    c = p.circuit('am2930_r_mux', 'r_mux')
    c.input('R_SEL', 2), c.input('D', 4), c.input('PC', 4), c.input('SUM', 4), c.output('RIN', 4)
    c.mux('R_SEL', ['D', 'PC', 'SUM', 'D'], out='RIN', width=4)
    return c


def a_mux(p):
    c = p.circuit('am2930_a_mux', 'a_mux')
    c.input('A_SRC', 2), c.input('PC', 4), c.input('R', 4), c.input('S', 4), c.output('A', 4)
    c.mux('A_SRC', [c.const(0, 4), 'PC', 'R', 'S'], out='A', width=4)
    return c


def b_mux(p):
    c = p.circuit('am2930_b_mux', 'b_mux')
    c.input('B_D'), c.input('B_R'), c.input('D', 4), c.input('R', 4), c.output('B', 4)
    c.mux('B_D', [c.mux('B_R', [c.const(0, 4), 'R'], width=4), 'D'], out='B', width=4)
    return c


def adder(p):
    c = p.circuit('am2930_adder', 'adder')
    c.input('A', 4), c.input('B', 4), c.input('CIN')
    c.output('SUM', 4), c.output('CN4'), c.output('G_n'), c.output('P_n')
    c.add('Adder', [('width', 4)], a='A', b='B', cin='CIN', out='SUM', cout='CN4')
    g = c.split(c.AND('A', 'B', width=4), 4)
    pp = c.split(c.OR('A', 'B', width=4), 4)
    for k in range(4):
        c.rename(g[k], 'g%d' % k)
        c.rename(pp[k], 'p%d' % k)
    c.expr('~(g3 | p3&g2 | p3&p2&g1 | p3&p2&p1&g0)', out='G_n')
    c.NAND('p0', 'p1', 'p2', 'p3', out='P_n')
    return c


def stack_mux(p):
    c = p.circuit('am2930_stack_mux', 'stack_mux')
    c.input('PUSH_D'), c.input('D', 4), c.input('PC', 4), c.output('DIN', 4)
    c.mux('PUSH_D', ['PC', 'D'], out='DIN', width=4)
    return c


def eq(c, a, b, w):
    out = c.tmp('eq')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=b, eq=out)
    return out


def stack_pointer(p):
    c = p.circuit('am2930_stack_pointer', 'stack_pointer')
    for n in ('CP', 'EN', 'RST', 'PUSH', 'POP'):
        c.input(n)
    c.output('SP', 5), c.output('FULL'), c.output('EMPTY_n'), c.output('FULL_n')
    empty = eq(c, 'SP', c.const(0, 5), 5)
    c.add('Comparator', [('width', 5), ('mode', 'unsigned')], a='SP', b=c.const(DEPTH, 5),
          eq='FULL')
    c.NOT(empty, out='EMPTY_n')
    c.expr('~(FULL | %s & PUSH)' % eq(c, 'SP', c.const(DEPTH - 1, 5), 5), out='FULL_n')
    up, dn = c.tmp('up'), c.tmp('dn')
    c.add('Adder', [('width', 5)], a='SP', b=c.const(1, 5), out=up)
    c.add('Subtractor', [('width', 5)], a='SP', b=c.const(1, 5), out=dn)
    pop = c.mux(c.expr('POP & ~%s' % empty), ['SP', dn], width=5)
    push = c.mux(c.expr('PUSH & ~FULL'), [pop, up], width=5)
    nxt = c.mux('RST', [push, c.const(0, 5)], width=5)
    c.add('Register', [('width', 5)], label='SP', q='SP', d=nxt, clk='CP', en='EN')
    return c


def stack(p):
    """Words 1-17; written at SP + 1, read at SP (0 reads as 0)."""
    c = p.circuit('am2930_stack', 'stack 17 x 4')
    c.input('CP'), c.input('WE'), c.input('SP', 5), c.input('DIN', 4), c.output('S', 4)
    wa = c.tmp('wa')
    c.add('Adder', [('width', 5)], a='SP', b=c.const(1, 5), out=wa)
    c.add('Decoder', [('select', 5)], sel=wa,
          **{'out%d' % k: 'ws%d' % k for k in range(1, DEPTH + 1)})
    z = c.const(0, 4)
    words = [z]
    for k in range(1, DEPTH + 1):
        words.append('m%d' % k)
        c.add('Register', [('width', 4)], label='S%d' % k, q='m%d' % k, d='DIN', clk='CP',
              en=c.AND('WE', 'ws%d' % k))
    c.mux('SP', words + [z] * (32 - len(words)), out='S', width=4)
    return c


def pc_mux(p):
    c = p.circuit('am2930_pc_mux', 'pc_mux')
    c.input('TO_PC'), c.input('SUM', 4), c.input('PC', 4), c.output('X', 4)
    c.mux('TO_PC', ['PC', 'SUM'], out='X', width=4)
    return c


def incrementer(p):
    c = p.circuit('am2930_incrementer', 'incrementer')
    c.input('X', 4), c.input('CI'), c.output('INC', 4), c.output('CI4')
    c.add('Adder', [('width', 4)], a='X', b=c.const(0, 4), cin='CI', out='INC', cout='CI4')
    return c


PINS_IN = [('CP', 1), ('I', 5), ('CC_n', 1), ('IEN_n', 1), ('RE_n', 1), ('OE_n', 1), ('D', 4),
           ('CN', 1), ('CI', 1)]
PINS_OUT = [('Y', 4), ('Y_oe', 1), ('CN4', 1), ('G_n', 1), ('P_n', 1), ('CI4', 1),
            ('EMPTY_n', 1), ('FULL_n', 1)]


def core(p, name='am2930', title='Am2930'):
    t = p.circuit(name, title)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    dec = {n: n.lower() for n, _ in DEC}
    t.sub(decoder(p), I='I', CC_n='CC_n', IEN_n='IEN_n', RE_n='RE_n', **dec)
    t.sub(r_mux(p), R_SEL='r_sel', D='D', PC='pc', SUM='sum', RIN='rin')
    t.sub(reg4(p, 'am2930_aux_register', 'aux_register', 'R'), CP='CP', EN='r_load', D='rin',
          Q='r')
    t.sub(a_mux(p), A_SRC='a_src', PC='pc', R='r', S='s', A='a')
    t.sub(b_mux(p), B_D='b_d', B_R='b_r', D='D', R='r', B='b')
    t.sub(adder(p), A='a', B='b', CIN=t.AND('add', 'CN'), SUM='sum', CN4='CN4', G_n='G_n',
          P_n='P_n')
    t.sub(stack_mux(p), PUSH_D='push_d', D='D', PC='pc', DIN='stk_din')
    t.OR('push_pc', 'push_d', out='push')
    t.sub(stack_pointer(p), CP='CP', EN='stk_en', RST='rst_sp', PUSH='push', POP='pop',
          SP='sp', FULL='full', EMPTY_n='EMPTY_n', FULL_n='FULL_n')
    t.sub(stack(p), CP='CP', WE=t.expr('stk_en & ~rst_sp & push & ~full'), SP='sp',
          DIN='stk_din', S='s')
    t.sub(pc_mux(p), TO_PC='to_pc', SUM='sum', PC='pc', X='x')
    t.sub(incrementer(p), X='x', CI=t.AND('CI', 'inc_ok'), INC='inc', CI4='CI4')
    t.sub(reg4(p, 'am2930_pc_register', 'pc_register', 'PC'), CP='CP', EN='stk_en', D='inc',
          Q='pc')
    t.add('Buffer', [('width', 4)], out='Y', **{'in': 'sum'})
    t.expr('~OE_n & ~y_off', out='Y_oe')
    return t


def build():
    p = circ.Project('am2930')
    core(p)
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, 4)
    m = model.PCU(4)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    names = ('I', 'CC_n', 'IEN_n', 'RE_n', 'OE_n', 'D', 'CN', 'CI')
    for line in buf.getvalue().split('\n')[:-1]:
        vals = [int(x, 16) for x in line.split()]
        o = m.cycle(*vals)
        ins = dict(zip(names, vals))
        v.row(dict(ins, CP=0, **{n: o[n] for n, _ in PINS_OUT}))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2930.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
