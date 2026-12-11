#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2951_CLK (logisim/am2951_clk.circ): the family
generator ../../Am2950/tools/am2950_logisim.py for part 2951, clocked.

Usage: LOGISIM_JAR=... am2951_clk_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2950', 'tools'))
import am2950_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2951', True)


if __name__ == '__main__':
    sys.exit(base.run('2951', True, root=os.path.join(HERE, '..')))
