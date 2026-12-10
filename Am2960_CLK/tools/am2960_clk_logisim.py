#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2960_CLK, block level
(logisim/am2960_clk.circ).

The Am2960's blocks (../../Am2960/tools/am2960_logisim.py) with the clocked
latches of rtl/am2960_clk_latch.v: Q = CLR ? 0 : EN ? D : R, and a register
R that loads Q on each CLK rise. The test runs the Am2960 model in its
clocked reading, one stimulus line per cycle: outputs checked with CLK LOW,
then the rising edge.

Usage: LOGISIM_JAR=... am2960_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2960', 'tools'))
import am2960_logisim as base  # noqa: E402
circ, model = base.circ, base.model


def build():
    p = circ.Project('am2960_clk')
    base.top(p, 'am2960_clk', 'Am2960_CLK', True)
    return p


def vectors(cycles=3000, seed=1):
    chip = model.Chip(clocked=True)
    v = circ.Vectors([('CLK', 1)] + base.PINS_IN + base.PINS_OUT, seq=True)
    for vals in base.stimulus(cycles, seed):
        s = dict(zip(base.FIELDS, vals))
        v.row(dict(s, CLK=0, **base.expected(chip, vals)))
        v.row(dict(s, CLK=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2960_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
