#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29114_CLK, block level
(logisim/am29114_clk.circ).

The Am29114's blocks (../../Am29114/tools/am29114_logisim.py) with the clocked
interrupt latch register of rtl/am29114_clk_intr_latches.v. The test runs the
Am29114 model's stimulus in its clocked reading (no sub-cycle pulses).

Usage: LOGISIM_JAR=... am29114_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29114', 'tools'))
import am29114_logisim as base  # noqa: E402
circ = base.circ
PINS_IN, PINS_OUT = base.PINS_IN, base.PINS_OUT


def build():
    p = circ.Project('am29114_clk', sim_limit=20000)
    base.top(p, 'am29114_clk', 'Am29114_CLK', True)
    return p


def vectors(cycles=3000, seed=1):
    return base.vectors(cycles, seed, clocked=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29114_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
