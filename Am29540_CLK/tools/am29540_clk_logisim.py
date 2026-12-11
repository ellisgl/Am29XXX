#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29540_CLK (logisim/am29540_clk.circ): the
Am29540 circuit (../../Am29540/tools/am29540_logisim.py) with the length and
type latches as edge-triggered registers enabled by their strobes. The test
runs the clocked model, two rows per line (outputs checked, then the edge).

Usage: LOGISIM_JAR=... am29540_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29540', 'tools'))
import am29540_logisim as base  # noqa: E402


def vectors(cycles=3000, seed=1):
    return base.vectors(cycles, seed, clocked=True)


if __name__ == '__main__':
    sys.exit(base.run('am29540_clk', clocked=True, root=os.path.join(HERE, '..')))
