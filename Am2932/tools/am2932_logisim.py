#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2932, block level (logisim/am2932.circ).

As in the RTL, the Am2930 (a subcircuit built by
../../Am2930/tools/am2930_logisim.py) behind an opcode map: a 16-way
multiplexer of constants turns each Am2932 instruction into its Am2930 one;
CC, IEN and OE are tied LOW and RE HIGH. The test runs the reference model's
random stimulus (tools/am2932_model.py gen) in Logisim, two rows per cycle.

Usage: LOGISIM_JAR=... am2932_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2930', 'tools'))
sys.path.insert(0, HERE)
import am2930_logisim as a30  # noqa: E402
import am2932_model as model  # noqa: E402
circ = a30.circ

# rtl/am2932.v: Am2932 instruction -> Am2930 instruction
OPMAP = [0, 31, 12, 13, 1, 17, 11, 28, 2, 6, 8, 16, 21, 22, 27, 10]

PINS_IN = [('CP', 1), ('I', 4), ('D', 4), ('CN', 1), ('CI', 1)]
PINS_OUT = [('Y', 4), ('Y_oe', 1), ('CN4', 1), ('CI4', 1), ('FULL_n', 1)]


def build():
    p = circ.Project('am2932')
    t = p.circuit('am2932', 'Am2932')
    core = a30.core(p)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    op = t.mux('I', [t.const(k, 5) for k in OPMAP], out='op', width=5)
    lo, hi = t.const(0), t.const(1)
    t.sub(core, CP='CP', I=op, CC_n=lo, IEN_n=lo, RE_n=hi, OE_n=lo, D='D', CN='CN', CI='CI',
          Y='Y', Y_oe='Y_oe', CN4='CN4', CI4='CI4', FULL_n='FULL_n')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, 4)
    m = model.core.PCU(4, model.TABLE_I)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        i, d, cn, ci = [int(x, 16) for x in line.split()]
        o = model.step(m, line)
        ins = dict(I=i, D=d, CN=cn, CI=ci)
        v.row(dict(ins, CP=0, **{n: o[n] for n, _ in PINS_OUT}))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2932.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
