#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29705_CLK, block level
(logisim/am29705_clk.circ).

The Am29705's structure (../../Am29705/tools/am29705_logisim.py) with
edge-triggered storage, as in rtl/: the RAM words load on the rising CLK
edge (with write-through read muxes) and the output latches are registers.
The test runs the Am29705 model's stimulus, one CLK cycle per line: inputs
with CLK LOW, then the rising edge (outputs checked).

Usage: LOGISIM_JAR=... am29705_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29705', 'tools'))
import am29705_logisim as base  # noqa: E402
circ, model = base.circ, base.model
PINS_IN, PINS_OUT = [('CLK', 1)] + base.PINS_IN, base.PINS_OUT


def build():
    p = circ.Project('am29705_clk')
    base.top(p, 'am29705_clk', 'Am29705_CLK', True)
    return p


def vectors(cycles=3000, seed=1):
    m = model.Am29705()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for s in base.lines(cycles, seed):
        out = base.expected(m, s)
        v.row(dict(s, CLK=0))
        v.row(dict(s, CLK=1, **out))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29705_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
