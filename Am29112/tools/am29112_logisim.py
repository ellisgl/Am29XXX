#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29112, block level
(logisim/am29112.circ).

One subcircuit per RTL module (rtl/am29112_<unit>.v). The instruction PLA
is a ROM addressed by I, PASS and the three test inputs (ZERO_SEL, ENOUGH,
SP_EMPTY), its table written from the RTL case statement; the displacement
mask of the data-width register is a 4 -> 8 ROM. The 33-word stack is
registers with a two-level read multiplexer.

The test runs the reference model (tools/am29112_model.py) on its random
stimulus for one chip (LSS HIGH, as tb/tb_am29112.v), two rows per cycle.

Usage: LOGISIM_JAR=... am29112_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29112_model as model  # noqa: E402

FLAGS = ['DEC_REQ', 'REL', 'REL_NEG', 'LD_LO', 'LD_UP', 'LD_TOS_CNT', 'LD_DW_D',
         'LD_DW_TOS', 'LD_CR', 'LD_INTV', 'EN_INT', 'DIS_INT', 'INT_RESET', 'D_OUT_EN', 'POP',
         'PUSH', 'SP_CLR']
Y_PC, Y_D, Y_TOS, Y_SUM, Y_MW, Y_ZERO = range(6)
PV_PC, PV_D, PV_CNT, PV_DW = range(4)


def pla_word(i, ps, zs, enough, sp_empty):
    """The RTL PLA's case statement: (YSEL, {flag: 0/1}, PUSH_V source)."""
    o = dict.fromkeys(FLAGS + ['SEL_UP'], 0)
    y, pv = Y_PC, PV_PC
    if i == 0:
        y, o['SP_CLR'], o['INT_RESET'] = Y_ZERO, 1, 1
    elif i == 1:
        if ps:
            o['PUSH'], pv = 1, PV_D
        else:
            o['LD_CR'] = 1
    elif i == 2:
        o['POP'], o['D_OUT_EN'] = 1, ps
    elif i in (3, 4, 5, 6, 21, 22):
        if ps:
            y = {3: Y_D, 4: Y_D, 5: Y_MW, 6: Y_MW, 21: Y_SUM, 22: Y_SUM}[i]
            o['PUSH'] = int(i in (4, 6, 22))
    elif i == 7:
        if ps:
            y, o['POP'] = Y_TOS, 1
    elif i in (8, 24):
        o['PUSH'], o['LD_LO' if i == 8 else 'LD_UP'] = 1, ps
    elif i in (9, 25):
        o['LD_LO' if i == 9 else 'LD_UP'], o['PUSH'], pv = 1, ps, PV_CNT
    elif i == 10:
        o['POP'], o['LD_LO'], o['LD_TOS_CNT'] = 1, 1, 1
    elif i == 11:
        o['SP_CLR' if ps else 'LD_INTV'] = 1
    elif i == 12:
        o['SEL_UP'], o['DEC_REQ'] = ps, 1
        if zs:
            o['POP'] = 1
        else:
            y = Y_TOS
    elif i == 13:
        o['SEL_UP'], o['DEC_REQ'] = ps, 1
        if not zs:
            y = Y_D
    elif i == 14:
        if ps:
            o['POP'] = 1
        else:
            y = Y_TOS
    elif i == 15:
        o['EN_INT' if ps else 'DIS_INT'] = 1
    elif i in (16, 17):
        o['SEL_UP'], o['DEC_REQ'] = i & 1, 1
        if ps:
            o['POP'] = 1
        elif not zs:
            y = Y_TOS
        else:
            y, o['POP'] = Y_D, 1
    elif i == 18:
        if ps:
            if not enough:
                y, o['POP'] = Y_TOS, 1
        elif not sp_empty:
            y = Y_D
    elif i in (19, 20):
        o['POP'], o['PUSH'] = 1, int(i == 20)
        y = Y_D if ps else Y_TOS
    elif i == 23:
        if ps:
            y, o['POP'] = Y_D, 1
    elif i == 26:
        o['POP'] = 1
        if ps:
            o['LD_UP'], o['LD_TOS_CNT'] = 1, 1
        else:
            o['LD_DW_TOS'] = 1
    elif i == 27:
        o['LD_DW_D'], o['PUSH'], pv = 1, ps, PV_DW
    else:
        o['REL'], o['REL_NEG'] = 1, i & 1
        if ps:
            y, o['PUSH'] = Y_SUM, (i >> 1) & 1
    return y, o, pv


def pla_table():
    t = []
    for a in range(1 << 9):
        y, o, pv = pla_word(a & 31, a >> 5 & 1, a >> 6 & 1, a >> 7 & 1, a >> 8 & 1)
        w = y | sum(o[f] << (3 + k) for k, f in enumerate(FLAGS)) | pv << (3 + len(FLAGS))
        t.append(w)
    return t


def pla(p):
    c = p.circuit('am29112_pla', 'pla')
    c.input('I', 5)
    for n in ('PASS', 'ZERO_SEL', 'ENOUGH', 'SP_EMPTY'):
        c.input(n)
    c.input('PUSH_PC', 8), c.input('CNT', 8), c.input('DW', 4), c.input('D', 8)
    c.output('YSEL', 3), c.output('SEL_UP')
    for f in FLAGS:
        c.output(f)
    c.output('PUSH_V', 8)
    dw = 3 + len(FLAGS) + 2
    c.rom(c.join(['I', 'PASS', 'ZERO_SEL', 'ENOUGH', 'SP_EMPTY'], [5, 1, 1, 1, 1]), 'word', 9,
          dw, pla_table(), label='PLA')
    # SEL_UP depends on I and PASS only; from its own ROM, as the counter's
    # ZERO_SEL (a PLA input) depends on it.
    c.rom(c.join(['I', 'PASS'], [5, 1]), 'SEL_UP', 6, 1,
          [pla_word(a & 31, a >> 5, 0, 0, 0)[1]['SEL_UP'] for a in range(64)], label='SEL')
    parts = c.bits('word', dw, [(0, 2)] + [(3 + k, 3 + k) for k in range(len(FLAGS))] +
                   [(dw - 2, dw - 1)])
    c.add('Buffer', [('width', 3)], out='YSEL', **{'in': parts[0]})
    for f, n in zip(FLAGS, parts[1:-1]):
        c.add('Buffer', out=f, **{'in': n})
    c.mux(parts[-1], ['PUSH_PC', 'D', 'CNT', c.join(['DW', c.const(0, 4)], [4, 4])],
          out='PUSH_V', width=8)
    return c


def condition(p):
    c = p.circuit('am29112_condition', 'condition')
    c.input('CC_n'), c.input('CCEN'), c.input('POL'), c.output('PASS')
    c.expr('(CCEN | ~CC_n) ^ POL', out='PASS')
    return c


def interrupt_logic(p):
    c = p.circuit('am29112_interrupt_logic', 'interrupt_logic')
    for n in ('CP', 'RST', 'RUN', 'MINTR_n', 'UINTR_n', 'INTD', 'CR0', 'CR2'):
        c.input(n)
    c.input('SP', 6)
    for n in ('EN_INT', 'DIS_INT', 'INT_RESET'):
        c.input(n)
    for n in ('MINTA_n', 'VEC', 'UINT', 'IRESET', 'PUSH_PEND'):
        c.output(n)
    c.mux('CR2', ['mack_d', 'mack'], out='VEC')
    c.expr('uint_r & ~VEC & ~RST', out='UINT')
    c.AND('RUN', 'INT_RESET', out='IRESET')
    c.NOT('mack', out='MINTA_n')
    c.expr('UINT | ~(RUN & EN_INT) & (RUN & DIS_INT | idf)', out='idf_next')
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='SP', b=c.const(29, 6),
          lt='room')                                    # 33 - SP >= 5
    nxt = {'idf': c.expr('RST | idf_next'),
           'mack': c.expr('~RST & ~MINTR_n & ~INTD & ~idf_next & ~IRESET & (~CR0 | room)'),
           'mack_d': c.expr('~RST & mack & ~IRESET'),
           'PUSH_PEND': c.expr('~RST & VEC & ~IRESET'),
           'uint_r': c.expr('~RST & ~IRESET & (~UINTR_n | uint_r & VEC)')}
    for q, d in nxt.items():
        c.add('Register', [('width', 1)], label=q.upper(), q=q, d=d, clk='CP')
    return c


def command_register(p):
    c = p.circuit('am29112_command_register', 'command_register')
    c.input('CP'), c.input('RESET'), c.input('LSS'), c.input('LOAD'), c.input('D', 3)
    c.output('CR', 3)
    rst = c.join([c.const(1), 'LSS', c.const(1)], [1, 1, 1])
    d = c.mux('RESET', [c.mux('LOAD', ['CR', 'D'], width=3), rst], width=3)
    c.add('Register', [('width', 3)], label='CR', q='CR', d=d, clk='CP')
    return c


def counter(p):
    c = p.circuit('am29112_counter', 'counter')
    for n in ('CP', 'LSS', 'EXT', 'RUN', 'SEL_UP', 'DEC_REQ', 'LD_LO', 'LD_UP', 'LD_TOS'):
        c.input(n)
    c.input('D', 8), c.input('TOS', 8), c.input('CIO_in'), c.input('CZIO_in')
    c.output('CNT', 8), c.output('ZERO_SEL'), c.output('CIO_out'), c.output('CZIO_out')
    c.add('Comparator', [('width', 8), ('mode', 'unsigned')], a='CNT', b=c.const(0, 8),
          eq='my_zero')
    c.expr('LSS & (EXT | SEL_UP) & CZIO_in | LSS & ~EXT & ~SEL_UP & my_zero'
           ' | ~LSS & EXT & my_zero & CIO_in | ~LSS & ~EXT & (SEL_UP & my_zero'
           ' | ~SEL_UP & CIO_in)', out='ZERO_SEL')
    c.expr('EXT & (LSS | CIO_in) | ~EXT & (SEL_UP & ~LSS | ~SEL_UP & LSS)', out='dec_mine')
    c.expr('RUN & DEC_REQ & ~ZERO_SEL & dec_mine', out='do_dec')
    c.expr('RUN & (LD_LO & (LSS | EXT) | LD_UP & (~LSS | EXT))', out='do_ld')
    c.add('Buffer', out='CIO_out', **{'in': 'my_zero'})
    c.add('Buffer', out='CZIO_out', **{'in': 'ZERO_SEL'})
    dec = c.tmp('dec')
    c.add('Subtractor', [('width', 8)], a='CNT', b=c.const(1, 8), out=dec)
    d = c.mux('do_ld', [c.mux('do_dec', ['CNT', dec], width=8),
                        c.mux('LD_TOS', ['D', 'TOS'], width=8)], width=8)
    c.add('Register', [('width', 8)], label='CNT', q='CNT', d=d, clk='CP')
    return c


def dmask(dw):
    return 0xFF if dw >= 8 else (1 << dw) - 1


def dwidth(p):
    c = p.circuit('am29112_dwidth', 'dwidth')
    c.input('CP'), c.input('LD_D'), c.input('LD_TOS'), c.input('D', 8), c.input('TOS', 4)
    c.input('NEG'), c.output('DW', 4), c.output('DISP', 8)
    c.rom('DW', 'mask', 4, 8, [dmask(k) for k in range(16)], label='MASK')
    nm = c.NOT('mask', width=8)
    c.OR(c.AND('D', 'mask', width=8), c.mux('NEG', [c.const(0, 8), nm], width=8), out='DISP',
         width=8)
    d4 = c.bits('D', 8, [(0, 3)])[0]
    d = c.mux('LD_D', [c.mux('LD_TOS', ['DW', 'TOS'], width=4), d4], width=4)
    c.add('Register', [('width', 4)], label='DW', q='DW', d=d, clk='CP')
    return c


def amux(p):
    c = p.circuit('am29112_amux', 'amux')
    c.input('REL'), c.input('MW_EN'), c.input('PC', 8), c.input('D', 8), c.input('DISP', 8)
    c.input('M', 4), c.output('A', 8), c.output('B', 8), c.output('MW', 8)
    c.mux('REL', ['D', 'PC'], out='A', width=8)
    m8 = c.join(['M', c.const(0, 4)], [4, 4])
    c.mux('REL', [c.mux('MW_EN', [c.const(0, 8), m8], width=8), 'DISP'], out='B', width=8)
    c.mux('MW_EN', ['D', c.join(['M', c.bits('D', 8, [(4, 7)])[0]], [4, 4])], out='MW',
          width=8)
    return c


def adder(p):
    c = p.circuit('am29112_adder', 'adder')
    c.input('LSS'), c.input('A', 8), c.input('B', 8), c.input('ACIO_in')
    c.output('SUM', 8), c.output('ACIO_out')
    c.add('Adder', [('width', 8)], a='A', b='B', cin=c.expr('~LSS & ACIO_in'), out='SUM',
          cout='ACIO_out')
    return c


def register(p):
    c = p.circuit('am29112_register', 'register')
    c.input('CP'), c.input('LOAD'), c.input('D', 8), c.output('Q', 8)
    c.add('Register', [('width', 8)], label='R', q='Q', d='D', clk='CP', en='LOAD')
    return c


def cmux(p):
    c = p.circuit('am29112_cmux', 'cmux')
    c.input('RST'), c.input('UINT'), c.input('RUN'), c.input('YSEL', 3)
    for n in ('PC', 'D', 'TOS', 'SUM', 'MW', 'INTVECT'):
        c.input(n, 8)
    c.output('Y', 8)
    z = c.const(0, 8)
    y = c.mux('YSEL', ['PC', 'D', 'TOS', 'SUM', 'MW', z, 'PC', 'PC'], width=8)
    y = c.mux('RUN', ['PC', y], width=8)
    y = c.mux('UINT', [y, 'INTVECT'], width=8)
    c.mux('RST', [y, z], out='Y', width=8)
    return c


def incrementer(p):
    c = p.circuit('am29112_incrementer', 'incrementer')
    c.input('LSS'), c.input('HOLD'), c.input('VEC'), c.input('CMUX', 8), c.input('Y_in', 8)
    c.input('PCIO_in'), c.output('INC', 8), c.output('PCIO_out')
    yb = c.mux(c.expr('VEC & ~HOLD'), ['CMUX', 'Y_in'], width=8)
    c.add('Adder', [('width', 8)], a=yb, b=c.const(0, 8), cin=c.expr('~HOLD & (LSS | PCIO_in)'),
          out='INC', cout='PCIO_out')
    return c


def stack_mux(p):
    c = p.circuit('am29112_stack_mux', 'stack_mux')
    for n in ('PUSH_PEND', 'RUN', 'POP', 'PUSH', 'SP_CLR'):
        c.input(n)
    c.input('PUSH_V', 8), c.input('INTRTN', 8)
    c.output('ST_POP'), c.output('ST_PUSH'), c.output('ST_SP_CLR'), c.output('ST_DIN', 8)
    c.expr('~PUSH_PEND & RUN & POP', out='ST_POP')
    c.expr('PUSH_PEND | RUN & PUSH', out='ST_PUSH')
    c.mux('PUSH_PEND', ['PUSH_V', 'INTRTN'], out='ST_DIN', width=8)
    c.AND('RUN', 'SP_CLR', out='ST_SP_CLR')
    return c


def stack_pointer(p):
    c = p.circuit('am29112_stack_pointer', 'stack_pointer')
    for n in ('CP', 'RST', 'SP_CLR', 'POP', 'PUSH'):
        c.input(n)
    c.output('SP', 6), c.output('WADDR', 6), c.output('STKERR')
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='SP', b=c.const(0, 6),
          eq='sp0')
    m1, p1 = c.tmp('m1'), c.tmp('p1')
    c.add('Subtractor', [('width', 6)], a='SP', b=c.const(1, 6), out=m1)
    sp1 = c.mux(c.expr('POP & ~sp0'), ['SP', m1], out='sp1', width=6)
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a=sp1, b=c.const(33, 6),
          eq='full')
    c.mux('full', [sp1, c.const(32, 6)], out='WADDR', width=6)
    c.add('Adder', [('width', 6)], a=sp1, b=c.const(1, 6), out=p1)
    nxt = c.mux(c.expr('PUSH & ~full'), [sp1, p1], width=6)
    nxt = c.mux(c.OR('RST', 'SP_CLR'), [nxt, c.const(0, 6)], width=6)
    c.add('Register', [('width', 6)], label='SP', q='SP', d=nxt, clk='CP')
    c.add('Register', [('width', 1)], label='OVF', q='ovf', clk='CP',
          d=c.expr('~RST & (ovf & ~POP | PUSH & full)'))
    c.add('Register', [('width', 1)], label='UNF', q='unf', clk='CP',
          d=c.expr('~RST & (unf | POP & sp0) & ~PUSH'))
    c.OR('ovf', 'unf', out='STKERR')
    return c


def stack(p):
    c = p.circuit('am29112_stack', 'stack 33 x 8')
    c.input('CP'), c.input('WE'), c.input('WADDR', 6), c.input('DIN', 8), c.input('SP', 6)
    c.output('TOS', 8)
    lo, a5 = c.bits('WADDR', 6, [(0, 4), (5, 5)])
    c.add('Decoder', [('select', 5)], sel=lo, **{'out%d' % k: 'ws%d' % k for k in range(32)})
    words = []
    for k in range(33):
        words.append('m%d' % k)
        en = c.expr('WE & ws%d & %s%s' % (k % 32, '' if k == 32 else '~', a5))
        c.add('Register', [('width', 8)], label='M%d' % k, q='m%d' % k, d='DIN', clk='CP',
              en=en)
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='SP', b=c.const(0, 6),
          eq='sp0')
    m1 = c.tmp('m1')
    c.add('Subtractor', [('width', 6)], a='SP', b=c.const(1, 6), out=m1)
    ra = c.mux('sp0', [m1, c.const(0, 6)], width=6)
    rlo, r5 = c.bits(ra, 6, [(0, 4), (5, 5)])
    c.mux(r5, [c.mux(rlo, words[:32], width=8, selw=5), 'm32'], out='TOS', width=8)
    return c


PINS_IN = [('CP', 1), ('RST', 1), ('I', 5), ('MODE', 2), ('CC_n', 1), ('CCEN', 1),
           ('POL', 1), ('M', 4), ('HOLD', 1), ('UINTR_n', 1), ('MINTR_n', 1), ('INTD', 1),
           ('LSS', 1), ('D_in', 8), ('Y_in', 8), ('ACIO_in', 1), ('PCIO_in', 1),
           ('CIO_in', 1), ('CZIO_in', 1)]
PINS_OUT = [('MINTA_n', 1), ('STKERR', 1), ('D_out', 8), ('D_oe', 1), ('Y_out', 8),
            ('Y_oe', 1), ('ACIO_out', 1), ('ACIO_oe', 1), ('PCIO_out', 1), ('PCIO_oe', 1),
            ('CIO_out', 1), ('CIO_oe', 1), ('CZIO_out', 1), ('CZIO_oe', 1)]


def build():
    p = circ.Project('am29112')
    t = p.circuit('am29112', 'Am29112')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    m0, m1 = t.split('MODE', 2)
    t.expr('%s & ~%s' % (m0, m1), out='ext')
    t.sub(condition(p), CC_n='CC_n', CCEN='CCEN', POL='POL', PASS='pass')
    space = t.tmp('space')
    t.add('Subtractor', [('width', 7)], a=t.const(33, 7), b=t.join(['sp', t.const(0)], [6, 1]),
          out=space)
    t.add('Comparator', [('width', 7), ('mode', 'unsigned')], a=space,
          b=t.join([t.bits('D_in', 8, [(0, 5)])[0], t.const(0)], [6, 1]), lt='short')
    t.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='sp', b=t.const(0, 6),
          eq='sp_empty')
    t.sub(pla(p), I='I', PASS='pass', ZERO_SEL='zero_sel', ENOUGH=t.NOT('short'),
          SP_EMPTY='sp_empty', PUSH_PC='pc', CNT='cnt', DW='dw', D='D_in', YSEL='ysel',
          PUSH_V='push_v', SEL_UP='sel_up', **{f: f.lower() for f in FLAGS})
    t.expr('~RST & ~uint & ~%s' % m1, out='run')
    cr0, cr1, cr2 = t.split('cr', 3)
    t.sub(interrupt_logic(p), CP='CP', RST='RST', RUN='run', MINTR_n='MINTR_n',
          UINTR_n='UINTR_n', INTD='INTD', CR0=cr0, CR2=cr2, SP='sp', EN_INT='en_int',
          DIS_INT='dis_int', INT_RESET='int_reset', MINTA_n='MINTA_n', VEC='vec', UINT='uint',
          IRESET='ireset', PUSH_PEND='push_pend')
    t.sub(command_register(p), CP='CP', RESET=t.OR('RST', 'ireset'), LSS='LSS',
          LOAD=t.AND('run', 'ld_cr'), D=t.bits('D_in', 8, [(0, 2)])[0], CR='cr')
    t.sub(counter(p), CP='CP', LSS='LSS', EXT='ext', RUN='run', SEL_UP='sel_up',
          DEC_REQ='dec_req', LD_LO='ld_lo', LD_UP='ld_up', LD_TOS='ld_tos_cnt', D='D_in',
          TOS='tos', CIO_in='CIO_in', CZIO_in='CZIO_in', CNT='cnt', ZERO_SEL='zero_sel',
          CIO_out='CIO_out', CZIO_out='CZIO_out')
    t.sub(dwidth(p), CP='CP', LD_D=t.AND('run', 'ld_dw_d'), LD_TOS=t.AND('run', 'ld_dw_tos'),
          D='D_in', TOS=t.bits('tos', 8, [(0, 3)])[0], NEG='rel_neg', DW='dw', DISP='disp')
    t.sub(amux(p), REL='rel', MW_EN=cr1, PC='pc', D='D_in', DISP='disp', M='M', A='add_a',
          B='add_b', MW='mw')
    t.sub(adder(p), LSS='LSS', A='add_a', B='add_b', ACIO_in='ACIO_in', SUM='sum',
          ACIO_out='ACIO_out')
    reg = register(p)
    t.sub(reg, CP='CP', LOAD=t.AND('run', 'ld_intv'), D='D_in', Q='intvect')
    t.sub(cmux(p), RST='RST', UINT='uint', RUN='run', YSEL='ysel', PC='pc', D='D_in',
          TOS='tos', SUM='sum', MW='mw', INTVECT='intvect', Y='cmux')
    t.sub(incrementer(p), LSS='LSS', HOLD='HOLD', VEC='vec', CMUX='cmux', Y_in='Y_in',
          PCIO_in='PCIO_in', INC='inc', PCIO_out='PCIO_out')
    one = t.const(1)
    t.sub(reg, CP='CP', LOAD=one, D='inc', Q='pc')
    t.sub(reg, CP='CP', LOAD=one, D='cmux', Q='intrtn')
    t.sub(stack_mux(p), PUSH_PEND='push_pend', RUN='run', POP='pop', PUSH='push',
          SP_CLR='sp_clr', PUSH_V='push_v', INTRTN='intrtn', ST_POP='st_pop',
          ST_PUSH='st_push', ST_SP_CLR='st_sp_clr', ST_DIN='st_din')
    t.sub(stack_pointer(p), CP='CP', RST='RST', SP_CLR='st_sp_clr', POP='st_pop',
          PUSH='st_push', SP='sp', WADDR='waddr', STKERR='STKERR')
    t.sub(stack(p), CP='CP', WE=t.expr('st_push & ~RST'), WADDR='waddr', DIN='st_din',
          SP='sp', TOS='tos')
    t.add('Buffer', [('width', 8)], out='Y_out', **{'in': 'cmux'})
    t.expr('~HOLD & ~vec', out='Y_oe')
    t.add('Buffer', [('width', 8)], out='D_out', **{'in': 'tos'})
    t.AND('run', 'd_out_en', out='D_oe')
    for n in ('ACIO_oe', 'PCIO_oe', 'CIO_oe'):
        t.add('Buffer', out=n, **{'in': 'LSS'})
    t.NOT('LSS', out='CZIO_oe')
    return p


STIM = ('I', 'MODE', 'CC_n', 'CCEN', 'POL', 'M', 'D_in', 'Y_in', 'HOLD', 'UINTR_n', 'MINTR_n',
        'INTD', 'RST', 'CZIO_in')


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, 1)
    seq = model.Seq(1)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n'):
        if not line.strip():
            continue
        vals = [int(x, 16) for x in line.split()]
        o = seq.step(*vals)
        ins = dict(zip(STIM, vals), LSS=1, ACIO_in=0, PCIO_in=0, CIO_in=0)
        exp = {k: o[k] for k in ('Y_out', 'Y_oe', 'D_oe', 'MINTA_n', 'STKERR')}
        if o['D_oe']:
            exp['D_out'] = o['D_out']
        v.row(dict(ins, CP=0, **exp))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29112.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
