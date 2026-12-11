#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2920 (logisim/am2920.circ): the register
(clock enable, asynchronous clear) and the three-state output as subcircuits.
The test runs the model's random stimulus, two rows per line (outputs
checked, then the CP edge).

Usage: LOGISIM_JAR=... am2920_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2920_model as model  # noqa: E402

PINS_IN = [('CP', 1), ('CLR_n', 1), ('E_n', 1), ('OE_n', 1), ('D', 8)]
PINS_OUT = [('Y', 8), ('Y_oe', 1)]


def build():
    p = circ.Project('am2920')
    t = p.circuit('am2920', 'Am2920')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    r = p.circuit('am2920_register', 'register')
    r.input('CP'), r.input('CLR_n'), r.input('E_n'), r.input('D', 8), r.output('Q', 8)
    r.add('Register', [('width', 8)], label='Q', q='Q', d='D', clk='CP',
          en=r.NOT('E_n'), clr=r.NOT('CLR_n'))
    o = p.circuit('am2920_output', 'three-state output')
    o.input('OE_n'), o.input('Q', 8), o.output('Y', 8), o.output('Y_oe')
    o.add('Buffer', [('width', 8)], out='Y', **{'in': 'Q'})
    o.NOT('OE_n', out='Y_oe')
    t.sub(r, CP='CP', CLR_n='CLR_n', E_n='E_n', D='D', Q='q')
    t.sub(o, OE_n='OE_n', Q='q', Y='Y', Y_oe='Y_oe')
    return p


def vectors(cycles=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am2920()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2920.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
