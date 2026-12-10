#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29334_CLK, block level
(logisim/am29334_clk.circ).

The Am29334's blocks (../../Am29334/tools/am29334_logisim.py) with the
clocked RAM words and output registers of rtl/am29334_clk_*.v. The test runs
the Am29334 model's stimulus, one line per CLK cycle: a row with CLK LOW,
then the rising edge, after which the outputs are checked.

Usage: LOGISIM_JAR=... am29334_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29334', 'tools'))
import am29334_logisim as base  # noqa: E402
circ, model = base.circ, base.model


def build():
    p = circ.Project('am29334_clk')
    base.top(p, 'am29334_clk', 'Am29334_CLK', True)
    return p


def vectors(cycles=3000, seed=1):
    m = model.Am29334()
    v = circ.Vectors([('CLK', 1)] + base.PINS_IN + base.PINS_OUT, seq=True)
    for s in base.stimulus(cycles, seed):
        o = m.step(s)
        v.row(dict(s, CLK=0))
        v.row(dict(s, CLK=1, YA=o['YA'], YA_oe=o['YA_oe'], YB=o['YB'], YB_oe=o['YB_oe']))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29334_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
