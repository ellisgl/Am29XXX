#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2922 (logisim/am2922.circ), gate level
for the multiplexer and output, as the datasheet's block diagram draws them.

Subcircuits follow the RTL modules (rtl/am2922_<unit>.v): the control
register (a 4-bit register, enabled by RE LOW, with an asynchronous clear),
the AND-OR multiplexer (eight 5-input ANDs of ME, the data line and the
decoded select), and the polarity XNOR with the three-state enable. The test
runs the reference model's random stimulus (tools/am2922_model.py gen): per
cycle, outputs checked with CP LOW, then the rising edge.

Usage: LOGISIM_JAR=... am2922_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2922_model as model  # noqa: E402


def control_register(p):
    c = p.circuit('am2922_control_register', 'select and polarity register')
    c.input('CP'), c.input('RE_n'), c.input('CLR_n'), c.input('SEL', 3), c.input('POL')
    c.output('Q_SEL', 3), c.output('Q_POL')
    c.add('Register', [('width', 4)], label='CTRL', q='q', d=c.join(['SEL', 'POL'], [3, 1]),
          clk='CP', en=c.NOT('RE_n'), clr=c.NOT('CLR_n'))
    s, pol = c.bits('q', 4, [(0, 2), (3, 3)])
    c.add('Buffer', [('width', 3)], out='Q_SEL', **{'in': s})
    c.add('Buffer', [('width', 1)], out='Q_POL', **{'in': pol})
    return c


def multiplexer(p):
    c = p.circuit('am2922_multiplexer', 'eight-input multiplexer')
    c.input('D', 8), c.input('SEL', 3), c.input('ME_n'), c.output('M')
    d = c.split('D', 8)
    a, b, cc = c.split('SEL', 3)
    na, nb, nc = c.NOT(a), c.NOT(b), c.NOT(cc)
    me = c.NOT('ME_n')
    terms = []
    for k in range(8):
        terms.append(c.AND(me, d[k], a if k & 1 else na, b if k & 2 else nb,
                           cc if k & 4 else nc))
    c.OR(*terms, out='M')
    return c


def output(p):
    c = p.circuit('am2922_output', 'polarity and output')
    c.input('M'), c.input('POL'), c.input('OE_n'), c.output('Y'), c.output('Y_oe')
    c.XOR('M', c.NOT('POL'), out='Y')                  # XNOR of M and POL
    c.NOT('OE_n', out='Y_oe')
    return c


PINS_IN = [('CP', 1), ('D', 8), ('A', 1), ('B', 1), ('C', 1), ('POL', 1), ('RE_n', 1),
           ('CLR_n', 1), ('ME_n', 1), ('OE_n', 1)]
PINS_OUT = [('Y', 1), ('Y_oe', 1)]


def build():
    p = circ.Project('am2922')
    t = p.circuit('am2922', 'Am2922')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(control_register(p), CP='CP', RE_n='RE_n', CLR_n='CLR_n',
          SEL=t.join(['A', 'B', 'C'], [1, 1, 1]), POL='POL', Q_SEL='q_sel', Q_POL='q_pol')
    t.sub(multiplexer(p), D='D', SEL='q_sel', ME_n='ME_n', M='m')
    t.sub(output(p), M='m', POL='q_pol', OE_n='OE_n', Y='Y', Y_oe='Y_oe')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am2922()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2922.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
