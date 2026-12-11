#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2958 (logisim/am2958.circ): two groups
of four inverting three-state buffers, one subcircuit used twice. The test
runs the model's random stimulus, one row per line.

Usage: LOGISIM_JAR=... am2958_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2958_model as model  # noqa: E402

PINS_IN = [('G1_n', 1), ('G2_n', 1), ('A1', 4), ('A2', 4)]
PINS_OUT = [('Y1', 4), ('Y1_oe', 1), ('Y2', 4), ('Y2_oe', 1)]


def build():
    p = circ.Project('am2958')
    t = p.circuit('am2958', 'Am2958')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    b = p.circuit('am2958_buffer', 'four inverting three-state buffers')
    b.input('G_n'), b.input('A', 4), b.output('Y', 4), b.output('Y_oe')
    b.NOT('A', out='Y', width=4)
    b.NOT('G_n', out='Y_oe')
    t.sub(b, G_n='G1_n', A='A1', Y='Y1', Y_oe='Y1_oe')
    t.sub(b, G_n='G2_n', A='A2', Y='Y2', Y_oe='Y2_oe')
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
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2958.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
