#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2940, block level (logisim/am2940.circ).

One subcircuit per RTL module (rtl/am2940_<unit>.v), from registers,
multiplexers, adders, comparators and gates. The test runs the reference
model's random stimulus (tools/am2940_model.py gen, one slice) in Logisim,
two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am2940_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2940_model as model  # noqa: E402


def eq(c, a, b, w, out=None):
    out = out or c.tmp('eq')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=b, eq=out)
    return out


def decoder(p):
    c = p.circuit('am2940_decoder', 'decoder')
    c.input('I', 3)
    for n in ('WR_CR', 'LD_ADDR', 'LD_WCNT', 'REIN', 'CNT'):
        c.output(n)
    c.output('YSEL', 2), c.output('D_OE')
    c.add('Decoder', [('select', 3)], sel='I', **{'out%d' % k: 'i%d' % k for k in range(8)})
    for n, k in (('WR_CR', 0), ('REIN', 4), ('LD_ADDR', 5), ('LD_WCNT', 6), ('CNT', 7)):
        c.add('Buffer', out=n, **{'in': 'i%d' % k})
    c.OR('i1', 'i2', 'i3', out='D_OE')
    c.mux('I', [c.const(3, 2), c.const(1, 2), c.const(2, 2)] + [c.const(3, 2)] * 5,
          out='YSEL', width=2)
    return c


def control_register(p):
    c = p.circuit('am2940_control_register', 'control_register')
    c.input('CP'), c.input('LOAD'), c.input('D', 3), c.output('CR', 3)
    c.add('Register', [('width', 3)], label='CR', q='CR', d='D', clk='CP', en='LOAD')
    return c


def register(p):
    c = p.circuit('am2940_register', 'register')
    c.input('CP'), c.input('LOAD'), c.input('D', 8), c.output('Q', 8)
    c.add('Register', [('width', 8)], label='REG', q='Q', d='D', clk='CP', en='LOAD')
    return c


def address_counter(p):
    c = p.circuit('am2940_address_counter', 'address_counter')
    for n in ('CP', 'LD_D', 'LD_AR', 'CNT', 'DOWN'):
        c.input(n)
    c.input('D', 8), c.input('AR', 8), c.input('ACI_n'), c.output('AC', 8), c.output('ACO_n')
    term = c.mux('DOWN', [eq(c, 'AC', c.const(0xFF, 8), 8), eq(c, 'AC', c.const(0, 8), 8)])
    c.expr('~(~ACI_n & %s)' % term, out='ACO_n')
    up, dn = c.tmp('up'), c.tmp('dn')
    c.add('Adder', [('width', 8)], a='AC', b=c.const(1, 8), out=up)
    c.add('Subtractor', [('width', 8)], a='AC', b=c.const(1, 8), out=dn)
    count = c.mux(c.expr('CNT & ~ACI_n'), ['AC', c.mux('DOWN', [up, dn], width=8)], width=8)
    nxt = c.mux('LD_D', [c.mux('LD_AR', [count, 'AR'], width=8), 'D'], width=8)
    c.add('Register', [('width', 8)], label='AC', q='AC', d=nxt, clk='CP')
    return c


def word_counter(p):
    c = p.circuit('am2940_word_counter', 'word_counter')
    for n in ('CP', 'LD_D', 'LD_WCR', 'CNT'):
        c.input(n)
    c.input('MODE', 2), c.input('D', 8), c.input('WCR', 8), c.input('WCI_n')
    c.output('WC', 8), c.output('WCO_n')
    zero, ones = eq(c, 'WC', c.const(0, 8), 8), eq(c, 'WC', c.const(0xFF, 8), 8)
    term = c.mux('MODE', [zero, ones, c.const(0), ones])
    c.expr('~(~WCI_n & %s)' % term, out='WCO_n')
    m1 = eq(c, 'MODE', c.const(1, 2), 2)
    m2 = eq(c, 'MODE', c.const(2, 2), 2)
    up, dn = c.tmp('up'), c.tmp('dn')
    c.add('Adder', [('width', 8)], a='WC', b=c.const(1, 8), out=up)
    c.add('Subtractor', [('width', 8)], a='WC', b=c.const(1, 8), out=dn)
    step = c.mux(zero_mode := eq(c, 'MODE', c.const(0, 2), 2), [up, dn], width=8)
    count = c.mux(c.expr('CNT & ~WCI_n & ~%s' % m2), ['WC', step], width=8)
    ld = c.mux('LD_D', ['WCR', 'D'], width=8)
    ld = c.mux(m1, [ld, c.const(0, 8)], width=8)
    nxt = c.mux(c.OR('LD_D', 'LD_WCR'), [count, ld], width=8)
    c.add('Register', [('width', 8)], label='WC', q='WC', d=nxt, clk='CP')
    del zero_mode
    return c


def transfer_complete(p):
    c = p.circuit('am2940_transfer_complete', 'transfer_complete')
    c.input('MODE', 2), c.input('WCI_n'), c.input('WC', 8), c.input('WCR', 8), c.input('AC', 8)
    c.output('DONE_out')
    plus1 = c.tmp('p1')
    c.add('Adder', [('width', 8)], a='WC', b=c.const(1, 8), out=plus1)
    m0 = c.mux('WCI_n', [eq(c, 'WC', c.const(1, 8), 8), eq(c, 'WC', c.const(0, 8), 8)])
    m1 = c.mux('WCI_n', [eq(c, plus1, 'WCR', 8), eq(c, 'WC', 'WCR', 8)])
    c.mux('MODE', [m0, m1, eq(c, 'WC', 'AC', 8), c.const(0)], out='DONE_out')
    return c


def data_mux(p):
    c = p.circuit('am2940_data_mux', 'data_mux')
    c.input('YSEL', 2), c.input('CR', 3), c.input('WC', 8), c.input('AC', 8), c.output('Y', 8)
    crw = c.join(['CR', c.const(0x1F, 5)], [3, 5])
    c.mux('YSEL', [c.const(0xFF, 8), crw, 'WC', 'AC'], out='Y', width=8)
    return c


PINS_IN = [('CP', 1), ('I', 3), ('D_in', 8), ('OEA_n', 1), ('ACI_n', 1), ('WCI_n', 1)]
PINS_OUT = [('D_out', 8), ('D_oe', 1), ('A', 8), ('A_oe', 1), ('ACO_n', 1), ('WCO_n', 1),
            ('DONE_out', 1)]


def build():
    p = circ.Project('am2940')
    t = p.circuit('am2940', 'Am2940')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(decoder(p), I='I', WR_CR='wr_cr', LD_ADDR='ld_addr', LD_WCNT='ld_wcnt', REIN='rein',
          CNT='cnt', YSEL='ysel', D_OE='D_oe')
    d3 = t.bits('D_in', 8, [(0, 2)])[0]
    t.sub(control_register(p), CP='CP', LOAD='wr_cr', D=d3, CR='cr')
    cr0, cr1, cr2 = t.split('cr', 3)
    mode = t.join([cr0, cr1], [1, 1])
    reg = register(p)
    t.sub(reg, CP='CP', LOAD='ld_addr', D='D_in', Q='ar')
    t.sub(reg, CP='CP', LOAD='ld_wcnt', D='D_in', Q='wcr')
    t.sub(address_counter(p), CP='CP', LD_D='ld_addr', LD_AR='rein', CNT='cnt', DOWN=cr2,
          D='D_in', AR='ar', ACI_n='ACI_n', AC='A', ACO_n='ACO_n')
    t.sub(word_counter(p), CP='CP', LD_D='ld_wcnt', LD_WCR='rein', CNT='cnt', MODE=mode,
          D='D_in', WCR='wcr', WCI_n='WCI_n', WC='wc', WCO_n='WCO_n')
    t.sub(transfer_complete(p), MODE=mode, WCI_n='WCI_n', WC='wc', WCR='wcr', AC='A',
          DONE_out='DONE_out')
    t.sub(data_mux(p), YSEL='ysel', CR='cr', WC='wc', AC='A', Y='D_out')
    t.NOT('OEA_n', out='A_oe')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, 1)
    sl = [model.Slice()]
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        i, d, oea_n, aci_n, wci_n = [int(x, 16) for x in line.split()]
        t = model.array_cycle(sl, i, d, oea_n, aci_n, wci_n)
        ins = dict(I=i, D_in=d, OEA_n=oea_n, ACI_n=aci_n, WCI_n=wci_n)
        outs = {k: t[k] for k in ('D_out', 'D_oe', 'A', 'A_oe', 'ACO_n', 'WCO_n')}
        if not outs['D_oe']:
            del outs['D_out']                  # not driven: don't care
        v.row(dict(ins, CP=0, DONE_out=t['DONE'], **outs))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2940.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
