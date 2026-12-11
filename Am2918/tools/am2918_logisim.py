#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2918 (logisim/am2918.circ): the register
and the three-state output as subcircuits. The test runs the model's random
stimulus, two rows per line (outputs checked, then the CP edge).

Usage: LOGISIM_JAR=... am2918_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2918_model as model  # noqa: E402

PINS_IN = [('CP', 1), ('D', 4), ('OE_n', 1)]
PINS_OUT = [('Q', 4), ('Y', 4), ('Y_oe', 1)]


def build():
    p = circ.Project('am2918')
    t = p.circuit('am2918', 'Am2918')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    r = p.circuit('am2918_register', 'register')
    r.input('CP'), r.input('D', 4), r.output('Q', 4)
    r.add('Register', [('width', 4)], label='Q', q='Q', d='D', clk='CP')
    o = p.circuit('am2918_output', 'three-state output')
    o.input('OE_n'), o.input('Q', 4), o.output('Y', 4), o.output('Y_oe')
    o.add('Buffer', [('width', 4)], out='Y', **{'in': 'Q'})
    o.NOT('OE_n', out='Y_oe')
    t.sub(r, CP='CP', D='D', Q='Q')
    t.sub(o, OE_n='OE_n', Q='Q', Y='Y', Y_oe='Y_oe')
    return p


def vectors(cycles=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am2918()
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
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2918.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
