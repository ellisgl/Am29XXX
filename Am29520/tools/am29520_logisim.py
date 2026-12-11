#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29520 (logisim/am29520.circ), and with
part '521' the Am29521: one subcircuit per RTL module, the register file (four
8-bit registers behind source muxes) and the output mux. The test runs the
reference model's random stimulus (tools/am29520_model.py gen), two rows per
line (outputs checked, then the CLK edge).

Usage: LOGISIM_JAR=... am29520_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29520_model as model  # noqa: E402

PINS_IN = [('CLK', 1), ('I', 2), ('D', 8), ('S', 2), ('OE_n', 1)]
PINS_OUT = [('Y', 8), ('Y_oe', 1)]


def registers(p, part):
    c = p.circuit('am29%s_registers' % part, 'register file')
    c.input('CLK'), c.input('I', 2), c.input('D', 8)
    for r in ('A1', 'A2', 'B1', 'B2'):
        c.output(r, 8)
    shift_a = 'A1' if part == '520' else 'A2'           # second level on I = 2
    shift_b = 'B1' if part == '520' else 'B2'           # second level on I = 1
    src = {'A1': ['D', 'A1', 'D', 'A1'], 'A2': ['A1', 'A2', shift_a, 'A2'],
           'B1': ['A2', 'D', 'B1', 'B1'], 'B2': ['B1', shift_b, 'B2', 'B2']}
    for r, ins in src.items():
        c.add('Register', [('width', 8)], label=r, q=r, clk='CLK', d=c.mux('I', ins, width=8))
    return c


def output_mux(p):
    c = p.circuit('am29520_output_mux', 'output mux')
    c.input('S', 2), c.input('OE_n')
    for r in ('A1', 'A2', 'B1', 'B2'):
        c.input(r, 8)
    c.output('Y', 8), c.output('Y_oe')
    c.mux('S', ['B2', 'B1', 'A2', 'A1'], out='Y', width=8)
    c.NOT('OE_n', out='Y_oe')
    return c


def build(part='520'):
    name = 'am29' + part
    p = circ.Project(name)
    t = p.circuit(name, 'Am29' + part)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    regs = dict(A1='a1', A2='a2', B1='b1', B2='b2')
    t.sub(registers(p, part), CLK='CLK', I='I', D='D', **regs)
    t.sub(output_mux(p), S='S', OE_n='OE_n', Y='Y', Y_oe='Y_oe', **regs)
    return p


def vectors(cycles=3000, seed=1, part='520'):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am29520(part)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CLK=0, **out))
        v.row(dict(s, CLK=1))
    return v


def run(part='520', root=None):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = root or os.path.join(HERE, '..')
    return circ.main(lambda: build(part), os.path.join(root, 'logisim', 'am29%s.circ' % part),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(cycles, seed, part))


if __name__ == '__main__':
    sys.exit(run())
