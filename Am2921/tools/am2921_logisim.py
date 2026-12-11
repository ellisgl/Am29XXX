#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2921 (logisim/am2921.circ): the decoder
and the polarity/three-state output as subcircuits. The test runs the
model's random stimulus, one row per line.

Usage: LOGISIM_JAR=... am2921_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2921_model as model  # noqa: E402

PINS_IN = [(n, 1) for n in model.FIELDS]
PINS_OUT = [('Y', 8), ('Y_oe', 1)]


def build():
    p = circ.Project('am2921')
    t = p.circuit('am2921', 'Am2921')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    d = p.circuit('am2921_decoder', 'one-of-eight decoder')
    d.input('CBA', 3)
    for n in ('E1_n', 'E2_n', 'E3', 'E4'):
        d.input(n)
    d.output('DEC', 8)
    en = d.AND(d.NOT('E1_n'), d.NOT('E2_n'), 'E3', 'E4')
    one = d.mux('CBA', [d.const(1 << i, 8) for i in range(8)], width=8, selw=3)
    d.mux(en, [d.const(0, 8), one], out='DEC', width=8)
    o = p.circuit('am2921_output', 'polarity and three-state output')
    for n in ('POL', 'OE1_n', 'OE2_n'):
        o.input(n)
    o.input('DEC', 8), o.output('Y', 8), o.output('Y_oe')
    o.XOR('DEC', o.mux('POL', [o.const(0, 8), o.const(0xFF, 8)], width=8), out='Y', width=8)
    o.AND(o.NOT('OE1_n'), o.NOT('OE2_n'), out='Y_oe')
    t.sub(d, CBA=t.join(['A', 'B', 'C'], [1, 1, 1]), E1_n='E1_n', E2_n='E2_n', E3='E3', E4='E4',
          DEC='dec')
    t.sub(o, POL='POL', OE1_n='OE1_n', OE2_n='OE2_n', DEC='dec', Y='Y', Y_oe='Y_oe')
    return p


def vectors(lines=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        v.row(dict(s, **model.outputs(s)))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2921.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
