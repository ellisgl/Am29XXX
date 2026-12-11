#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2914_CLK, block level
(logisim/am2914_clk.circ).

The Am2914's blocks (../../Am2914/tools/am2914_logisim.py) with the clocked
interrupt latches of rtl/am2914_clk_intr_latches.v. The test runs the Am2914
model's stimulus with the same vector rows as the Am2914 circuit.

Usage: LOGISIM_JAR=... am2914_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2914', 'tools'))
import am2914_logisim as base  # noqa: E402
circ = base.circ
PINS_IN, PINS_OUT = base.PINS_IN, base.PINS_OUT
vectors = base.vectors


def build():
    p = circ.Project('am2914_clk', sim_limit=20000)
    base.top(p, 'am2914_clk', 'Am2914_CLK', True)
    return p


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2914_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
