#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29331, block level
(logisim/am29331.circ).

One subcircuit per RTL module (rtl/am29331_<unit>.v). The instruction
decoder is a ROM addressed by I, FC, TEST and C_IS_1, its table written from
the RTL's case statement.

The test runs the reference model (tools/am29331_model.py) on its random
stimulus, two rows per cycle (outputs checked with CP LOW). The bidirectional
pins are split as in the RTL: each _in pin carries what tb/tb_am29331.v puts
on the line (the chip's own value while it drives it, unless FORCE overrides,
else another device's). Where the model's value is undefined (stack words
never written) the pin is set to 0 and the outputs that follow from it are
not checked, as in the model's own check.

Usage: LOGISIM_JAR=... am29331_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29331_model as model  # noqa: E402

DEC = [('YSEL', 3), ('PUSH', 1), ('POP', 1), ('PSEL', 2), ('CSEL', 3), ('TOS_C', 1),
       ('RESET_SP', 1), ('COMP_SET', 1), ('COMP_CLR', 1), ('D_TOS', 1)]


def decode(i, fc, test, c_is_1):
    """The RTL instruction decoder: {field: value}."""
    inst = 0x30 if fc else i
    cond = (test | inst >> 5) & 1 ^ (inst >> 4 & 1)
    k, mid = inst & 3, inst >> 2 & 3
    o = dict.fromkeys([n for n, _ in DEC], 0)
    o['D_TOS'] = int(inst == 0x34)
    if inst >> 4 != 3:
        if mid != 3:
            tgt = mid + 1
            if k == 0:
                if cond:
                    o['YSEL'] = tgt
            elif k == 1:
                if cond:
                    o['YSEL'], o['PUSH'] = tgt, 1
            elif k == 2:
                if cond:
                    o['YSEL'], o['POP'] = tgt, 1
            else:
                o['CSEL'] = 4
                if cond and not c_is_1:
                    o['YSEL'] = tgt
        else:
            if k == 0:
                if cond:
                    o['YSEL'] = 4
                else:
                    o['POP'] = 1
            elif k == 1:
                if cond:
                    o['YSEL'], o['POP'], o['PUSH'] = 4, 1, 1
            elif k == 2:
                if cond:
                    o['YSEL'], o['POP'] = 4, 1
            else:
                o['CSEL'] = 4
                if cond and not c_is_1:
                    o['YSEL'] = 4
                else:
                    o['POP'] = 1
    else:
        o.update({1: dict(PUSH=1, CSEL=1), 2: dict(CSEL=4), 3: dict(PUSH=1), 4: dict(POP=1),
                  5: dict(PUSH=1, PSEL=1), 6: dict(RESET_SP=1), 7: dict(PUSH=1, CSEL=2),
                  8: dict(POP=1, CSEL=3), 9: dict(PUSH=1, PSEL=2), 10: dict(TOS_C=1, CSEL=3),
                  11: dict(PUSH=1, PSEL=2, CSEL=1), 12: dict(CSEL=1), 13: dict(CSEL=2),
                  14: dict(COMP_SET=1), 15: dict(COMP_CLR=1)}.get(inst & 15, {}))
    return o


def instr_decode(p):
    c = p.circuit('am29331_instr_decode', 'instr_decode')
    c.input('I', 6), c.input('FC'), c.input('TEST'), c.input('C_IS_1')
    for n, w in DEC:
        c.output(n, w)
    table = []
    for a in range(1 << 9):
        o = decode(a & 63, a >> 6 & 1, a >> 7 & 1, a >> 8 & 1)
        word, lo = 0, 0
        for n, w in DEC:
            word |= o[n] << lo
            lo += w
        table.append(word)
    width = sum(w for _, w in DEC)
    c.rom(c.join(['I', 'FC', 'TEST', 'C_IS_1'], [6, 1, 1, 1]), 'word', 9, width, table,
          label='DECODE')
    lo, ranges = 0, []
    for _, w in DEC:
        ranges.append((lo, lo + w - 1))
        lo += w
    for (n, w), part in zip(DEC, c.bits('word', width, ranges)):
        c.add('Buffer', [('width', w)], out=n, **{'in': part})
    return c


def test_logic(p):
    c = p.circuit('am29331_test_logic', 'test_logic')
    c.input('T', 4), c.output('TL', 4)
    cy, n, v, z = c.split('T', 4)
    nv = c.XOR(n, v)
    c.join([c.OR(cy, z), c.OR(c.NOT(cy), z), nv, c.OR(nv, z)], [1] * 4, out='TL')
    return c


def test_mux(p):
    c = p.circuit('am29331_test_mux', 'test_mux')
    c.input('S', 4), c.input('T', 12), c.input('TL', 4), c.output('TEST')
    c.mux('S', c.split('T', 12) + c.split('TL', 4), out='TEST', selw=4)
    return c


def multiway_mux(p):
    c = p.circuit('am29331_multiway_mux', 'multiway_mux')
    c.input('D', 16), c.input('M', 16), c.output('DM', 16)
    d10, d15_4 = c.bits('D', 16, [(0, 1), (4, 15)])
    mx = c.mux(d10, c.bits('M', 16, [(4 * k, 4 * k + 3) for k in range(4)]), width=4)
    c.join([mx, d15_4], [4, 12], out='DM')
    return c


def address_mux(p):
    c = p.circuit('am29331_address_mux', 'address_mux')
    c.input('YSEL', 3), c.input('RST')
    for n in ('INC', 'D', 'A', 'DM', 'TOS'):
        c.input(n, 16)
    c.output('Y', 16)
    y = c.mux('YSEL', ['INC', 'D', 'A', 'DM', 'TOS', 'INC', 'INC', 'INC'], width=16)
    c.mux('RST', [y, c.const(0, 16)], out='Y', width=16)
    return c


def interrupt_logic(p):
    c = p.circuit('am29331_interrupt_logic', 'interrupt_logic')
    for n in ('CP', 'EN', 'RST', 'HOLD', 'INTR', 'INTEN'):
        c.input(n)
    c.output('INT'), c.output('INT_PUSH')
    c.expr('INTR & INTEN & ~RST & ~HOLD', out='INT')
    c.add('Register', [('width', 1)], label='INT_PUSH', q='INT_PUSH', d='INT', clk='CP',
          en='EN')
    return c


def interrupt_mux(p):
    c = p.circuit('am29331_interrupt_mux', 'interrupt_mux')
    c.input('INT'), c.input('ADDR', 16), c.input('Y_BUS', 16), c.output('NEXT', 16)
    c.mux('INT', ['ADDR', 'Y_BUS'], out='NEXT', width=16)
    return c


def int_ret_addr_reg(p):
    c = p.circuit('am29331_int_ret_addr_reg', 'int_ret_addr_reg')
    c.input('CP'), c.input('EN'), c.input('RST'), c.input('D', 16), c.output('Q', 16)
    c.add('Register', [('width', 16)], label='IRAR', q='Q', clk='CP', en='EN',
          d=c.mux('RST', ['D', c.const(0, 16)], width=16))
    return c


def address_register(p):
    c = p.circuit('am29331_address_register', 'address_register')
    c.input('CP'), c.input('EN'), c.input('CIN_n'), c.input('D', 16)
    c.output('AR', 16), c.output('INC', 16)
    c.add('Register', [('width', 16)], label='AR', q='AR', d='D', clk='CP', en='EN')
    c.add('Adder', [('width', 16)], a='AR', b=c.const(0, 16), cin=c.NOT('CIN_n'), out='INC')
    return c


def counter_mux(p):
    c = p.circuit('am29331_counter_mux', 'counter_mux')
    c.input('CSEL', 3)
    for n in ('C', 'D', 'A', 'TOS'):
        c.input(n, 16)
    c.output('CN', 16)
    dec = c.tmp('dec')
    c.add('Subtractor', [('width', 16)], a='C', b=c.const(1, 16), out=dec)
    c.mux('CSEL', ['C', 'D', 'A', 'TOS', dec, 'C', 'C', 'C'], out='CN', width=16)
    return c


def counter(p):
    c = p.circuit('am29331_counter', 'counter')
    c.input('CP'), c.input('EN'), c.input('D', 16), c.output('C', 16), c.output('C_IS_1')
    c.add('Register', [('width', 16)], label='C', q='C', d='D', clk='CP', en='EN')
    c.add('Comparator', [('width', 16), ('mode', 'unsigned')], a='C', b=c.const(1, 16),
          eq='C_IS_1')
    return c


def stack_mux(p):
    c = p.circuit('am29331_stack_mux', 'stack_mux')
    c.input('INT_PUSH'), c.input('PSEL', 2)
    for n in ('IRAR', 'INC', 'D', 'C'):
        c.input(n, 16)
    c.output('V', 16)
    v = c.mux('PSEL', ['INC', 'D', 'C', 'INC'], width=16)
    c.mux('INT_PUSH', [v, 'IRAR'], out='V', width=16)
    return c


def sp(p):
    c = p.circuit('am29331_sp', 'sp')
    for n in ('CP', 'EN', 'CLR', 'PUSH', 'POP'):
        c.input(n)
    c.output('SP', 6), c.output('AFULL')
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='SP', b=c.const(28, 6),
          lt='lt28')
    c.NOT('lt28', out='AFULL')
    up, dn = c.tmp('up'), c.tmp('dn')
    c.add('Adder', [('width', 6)], a='SP', b=c.const(1, 6), out=up)
    c.add('Subtractor', [('width', 6)], a='SP', b=c.const(1, 6), out=dn)
    nxt = c.mux(c.join(['PUSH', 'POP'], [1, 1]), ['SP', up, dn, 'SP'], width=6)
    nxt = c.mux('CLR', [nxt, c.const(0, 6)], width=6)
    c.add('Register', [('width', 6)], label='SP', q='SP', d=nxt, clk='CP', en='EN')
    return c


def stack(p):
    c = p.circuit('am29331_stack', 'stack 32 x 16 + TOS')
    c.input('CP'), c.input('EN'), c.input('SP', 5), c.input('PUSH'), c.input('POP')
    c.input('TOS_C'), c.input('V', 16), c.input('C', 16), c.output('TOS', 16)
    below, under = c.tmp('below'), c.tmp('under')
    c.add('Subtractor', [('width', 5)], a='SP', b=c.const(1, 5), out=below)
    c.add('Subtractor', [('width', 5)], a='SP', b=c.const(2, 5), out=under)
    c.add('Decoder', [('select', 5)], sel=below, **{'out%d' % k: 'w%d' % k for k in range(32)})
    we = c.expr('EN & PUSH & ~POP')
    words = []
    for k in range(32):
        words.append('m%d' % k)
        c.add('Register', [('width', 16)], label='M%d' % k, q='m%d' % k, d='TOS', clk='CP',
              en=c.AND(we, 'w%d' % k))
    popped = c.mux(under, words, width=16, selw=5)
    nxt = c.mux('TOS_C', ['TOS', 'C'], width=16)
    nxt = c.mux('POP', [nxt, popped], width=16)
    nxt = c.mux('PUSH', [nxt, 'V'], width=16)
    c.add('Register', [('width', 16)], label='TOS', q='TOS', d=nxt, clk='CP', en='EN')
    return c


def dbus_mux(p):
    c = p.circuit('am29331_dbus_mux', 'dbus_mux')
    c.input('D_TOS'), c.input('SP', 6), c.input('TOS', 16), c.output('DOUT', 16)
    c.mux('D_TOS', [c.join(['SP', c.const(0, 10)], [6, 10]), 'TOS'], out='DOUT', width=16)
    return c


def comp_reg(p):
    c = p.circuit('am29331_comp_reg', 'comp_reg')
    for n in ('CP', 'EN', 'RST', 'SET', 'CLR'):
        c.input(n)
    c.input('D', 16), c.output('R', 16), c.output('ENABLED')
    off = c.OR('RST', 'CLR')
    c.add('Register', [('width', 16)], label='R', q='R', d='D', clk='CP',
          en=c.expr('EN & ~%s & SET' % off))
    c.add('Register', [('width', 1)], label='ENABLED', q='ENABLED', clk='CP',
          en=c.expr('EN & (%s | SET)' % off), d=c.NOT(off))
    return c


def comparator(p):
    c = p.circuit('am29331_comparator', 'comparator')
    c.input('RST'), c.input('ENABLED'), c.input('ADDR', 16), c.input('R', 16), c.output('EQUAL')
    c.add('Comparator', [('width', 16), ('mode', 'unsigned')], a='ADDR', b='R', eq='same')
    c.expr('~RST & ENABLED & same', out='EQUAL')
    return c


def error_check(p):
    c = p.circuit('am29331_error_check', 'error_check')
    c.input('EN_Y'), c.input('EN_D'), c.input('EN_C')
    for n in ('Y_OWN', 'Y_PIN', 'D_OWN', 'D_PIN'):
        c.input(n, 16)
    c.input('C_OWN', 3), c.input('C_PIN', 3), c.output('ERROR')
    for n, w in (('Y', 16), ('D', 16), ('C', 3)):
        c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=n + '_OWN', b=n + '_PIN',
              eq=n + '_EQ')
    c.expr('EN_Y & ~Y_EQ | EN_D & ~D_EQ | EN_C & ~C_EQ', out='ERROR')
    return c


PINS_IN = [('CP', 1), ('RST_n', 1), ('I', 6), ('S', 4), ('T', 12), ('M', 16), ('A', 16),
           ('D_in', 16), ('Y_in', 16), ('CIN_n', 1), ('FC', 1), ('INTR', 1), ('INTEN', 1),
           ('INTA_n_in', 1), ('HOLD', 1), ('OED', 1), ('SLAVE', 1), ('AFULL_in', 1),
           ('EQUAL_in', 1)]
PINS_OUT = [('D_out', 16), ('D_oe', 1), ('Y_out', 16), ('Y_oe', 1), ('INTA_n_out', 1),
            ('INTA_n_oe', 1), ('AFULL_out', 1), ('AFULL_oe', 1), ('EQUAL_out', 1),
            ('EQUAL_oe', 1), ('ERROR', 1)]


def build():
    p = circ.Project('am29331')
    t = p.circuit('am29331', 'Am29331')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.NOT('RST_n', out='rst')
    t.NOT('HOLD', out='run')
    t.AND('run', 'RST_n', out='go')
    t.sub(test_logic(p), T=t.bits('T', 12, [(8, 11)])[0], TL='tl')
    t.sub(test_mux(p), S='S', T='T', TL='tl', TEST='test')
    t.sub(instr_decode(p), I='I', FC='FC', TEST='test', C_IS_1='c_is_1', YSEL='ysel',
          PUSH='push', POP='pop', PSEL='psel', CSEL='csel', TOS_C='tos_c',
          RESET_SP='reset_sp', COMP_SET='comp_set', COMP_CLR='comp_clr', D_TOS='d_tos')
    t.sub(multiway_mux(p), D='D_in', M='M', DM='dm')
    t.sub(address_mux(p), YSEL='ysel', RST='rst', INC='inc', D='D_in', A='A', DM='dm',
          TOS='tos', Y='addr')
    t.sub(interrupt_logic(p), CP='CP', EN='run', RST='rst', HOLD='HOLD', INTR='INTR',
          INTEN='INTEN', INT='int_acc', INT_PUSH='int_push')
    t.sub(interrupt_mux(p), INT='int_acc', ADDR='addr', Y_BUS='Y_in', NEXT='next')
    t.sub(int_ret_addr_reg(p), CP='CP', EN='run', RST='rst', D='addr', Q='irar')
    t.sub(address_register(p), CP='CP', EN='run', CIN_n='CIN_n', D='next', INC='inc')
    t.sub(counter_mux(p), CSEL='csel', C='cnt', D='D_in', A='A', TOS='tos', CN='cnt_next')
    t.sub(counter(p), CP='CP', EN='go', D='cnt_next', C='cnt', C_IS_1='c_is_1')
    t.sub(stack_mux(p), INT_PUSH='int_push', PSEL='psel', IRAR='irar', INC='inc', D='D_in',
          C='cnt', V='pushv')
    pushes = t.OR('push', 'int_push')
    t.sub(sp(p), CP='CP', EN='run', CLR=t.OR('rst', 'reset_sp'), PUSH=pushes, POP='pop',
          SP='sp', AFULL='AFULL_out')
    t.sub(stack(p), CP='CP', EN='go', SP=t.bits('sp', 6, [(0, 4)])[0], PUSH=pushes, POP='pop',
          TOS_C='tos_c', V='pushv', C='cnt', TOS='tos')
    t.sub(dbus_mux(p), D_TOS=t.AND('d_tos', 'RST_n'), SP='sp', TOS='tos', DOUT='D_out')
    t.sub(comp_reg(p), CP='CP', EN='run', RST='rst', SET='comp_set', CLR='comp_clr', D='D_in',
          R='r', ENABLED='comp_en')
    t.sub(comparator(p), RST='rst', ENABLED='comp_en', ADDR='next', R='r', EQUAL='EQUAL_out')
    t.expr('run & ~int_acc', out='en_y')
    t.expr('OED & RST_n & run', out='en_d')
    t.add('Buffer', [('width', 16)], out='Y_out', **{'in': 'addr'})
    t.NOT('int_acc', out='INTA_n_out')
    t.expr('en_y & ~SLAVE', out='Y_oe')
    t.expr('en_d & ~SLAVE', out='D_oe')
    for n in ('INTA_n_oe', 'AFULL_oe', 'EQUAL_oe'):
        t.expr('run & ~SLAVE', out=n)
    t.sub(error_check(p), EN_Y='en_y', EN_D='en_d', EN_C='run', Y_OWN='addr', Y_PIN='Y_in',
          D_OWN='D_out', D_PIN='D_in',
          C_OWN=t.join(['EQUAL_out', 'AFULL_out', 'INTA_n_out'], [1, 1, 1]),
          C_PIN=t.join(['EQUAL_in', 'AFULL_in', 'INTA_n_in'], [1, 1, 1]), ERROR='ERROR')
    return p


OUTMAP = dict(Y='Y_out', Y_oe='Y_oe', D='D_out', D_oe='D_oe', INTA='INTA_n_out',
              INTA_oe='INTA_n_oe', AF='AFULL_out', AF_oe='AFULL_oe', EQ='EQUAL_out',
              EQ_oe='EQUAL_oe', ERR='ERROR')
# pin -> (model output, its enable, FORCE bit, value from another device)
BUS = dict(Y_in=('Y', 'Y_oe', 0, 'Y'), D_in=('D', 'D_oe', 1, 'D'),
           INTA_n_in=('INTA', 'INTA_oe', 2, 'INTA_x'), AFULL_in=('AF', 'AF_oe', 3, 'AF_x'),
           EQUAL_in=('EQ', 'EQ_oe', 4, 'EQ_x'))


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    chip = model.Seq()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    plain = ['I', 'S', 'T', 'M', 'A', 'CIN_n', 'FC', 'RST_n', 'INTR', 'INTEN', 'HOLD', 'OED',
             'SLAVE']
    for line in buf.getvalue().split('\n'):
        if not line.strip():
            continue
        s = {k: int(x, 16) for k, x in zip(model.FIELDS, line.split())}
        chip.slave = bool(s['SLAVE'])
        out, plan = chip.outputs(s)
        chip.clock(plan)
        ins = {k: s[k] for k in plain}
        for pin, (own, oe, bit, ext) in BUS.items():
            val = out[own] if out[oe] and not (s['FORCE'] >> bit) & 1 else s[ext]
            ins[pin] = 0 if val is None else val
        exp = {OUTMAP[k]: x for k, x in out.items() if x is not None}
        v.row(dict(ins, CP=0, **exp))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29331.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
