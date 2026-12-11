#!/usr/bin/env python3
"""Logisim Evolution circuits for the Am2954 and Am2955 (logisim/am2954.circ,
../Am2955/logisim/am2955.circ): the register and the three-state output as
subcircuits. The test runs the family model's random stimulus, two rows per
line (outputs checked, then the CP edge).

Usage: LOGISIM_JAR=... am2954_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2954_model as model  # noqa: E402

PINS_IN = [('CP', 1), ('OE_n', 1), ('D', 8)]
PINS_OUT = [('Y', 8), ('Y_oe', 1)]


def build(part='2954', clocked=False):
    name = 'am' + part
    p = circ.Project(name)
    t = p.circuit(name, 'Am' + part)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    r = p.circuit('am2954_register', 'register')
    r.input('CP'), r.input('D', 8), r.output('Q', 8)
    r.add('Register', [('width', 8)], label='Q', q='Q', d='D', clk='CP')
    o = p.circuit('am2954_output', 'three-state output' + (' (inverting)' if part == '2955' else ''))
    o.input('OE_n'), o.input('Q', 8), o.output('Y', 8), o.output('Y_oe')
    if part == '2955':
        o.NOT('Q', out='Y', width=8)
    else:
        o.add('Buffer', [('width', 8)], out='Y', **{'in': 'Q'})
    o.NOT('OE_n', out='Y_oe')
    t.sub(r, CP='CP', D='D', Q='q')
    t.sub(o, OE_n='OE_n', Q='q', Y='Y', Y_oe='Y_oe')
    return p


def vectors(lines=3000, seed=1, part='2954', clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    m = model.Am2954(part)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


def run(part='2954', clocked=False, root=None):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = root or os.path.join(HERE, '..')
    return circ.main(lambda: build(part), os.path.join(root, 'logisim', 'am%s.circ' % part),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(lines, seed, part))


if __name__ == '__main__':
    sys.exit(run())
