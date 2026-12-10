#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29337 (logisim/am29337.circ).

One subcircuit per RTL module (rtl/am29337_<unit>.v): the two bounds
registers and the two magnitude comparators (sign bits flipped for signed
compares, then an unsigned compare with carry-in for equality).
The test runs the reference model's random stimulus (tools/am29337_model.py
gen) in Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am29337_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29337_model as model  # noqa: E402


def register(p):
    c = p.circuit('am29337_register', 'register')
    c.input('CP'), c.input('EN'), c.input('D', 16), c.output('Q', 16)
    c.add('Register', [('width', 16)], label='REG', q='Q', d='D', clk='CP', en='EN')
    return c


def comparator(p):
    """CO = A < B, or A = B and CI; SIGNED flips both sign bits first."""
    c = p.circuit('am29337_comparator', 'comparator')
    c.input('A', 16), c.input('B', 16), c.input('CI'), c.input('SIGNED'), c.output('CO')
    flip = c.join([c.const(0, 15), 'SIGNED'], [15, 1])
    ua = c.XOR('A', flip, width=16)
    ub = c.XOR('B', flip, width=16)
    c.add('Comparator', [('width', 16), ('mode', 'unsigned')], a=ua, b=ub, lt='LT', eq='EQ')
    c.expr('LT | EQ & CI', out='CO')
    return c


PINS_IN = [('CP', 1), ('D', 16), ('ENL', 1), ('ENU', 1), ('CIL', 1), ('CIU', 1), ('SIGNED', 1)]
PINS_OUT = [('COL', 1), ('COU', 1), ('OOB', 1)]


def build():
    p = circ.Project('am29337')
    top = p.circuit('am29337', 'Am29337')
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    reg, cmp_ = register(p), comparator(p)
    top.sub(reg, CP='CP', EN='ENL', D='D', Q='lower')
    top.sub(reg, CP='CP', EN='ENU', D='D', Q='upper')
    top.sub(cmp_, A='lower', B='D', CI='CIL', SIGNED='SIGNED', CO='COL')
    top.sub(cmp_, A='D', B='upper', CI='CIU', SIGNED='SIGNED', CO='COU')
    top.NAND('COL', 'COU', out='OOB')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am29337()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        col, cou, oob = m.step(s)[:3]
        v.row(dict(s, CP=0, COL=col, COU=cou, OOB=oob))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29337.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
