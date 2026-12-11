#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2917_CLK (logisim/am2917_clk.circ): the family
generator ../../Am2915/tools/am2915_logisim.py for part 2917, clocked.

Usage: LOGISIM_JAR=... am2917_clk_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2915', 'tools'))
import am2915_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2917', True)


if __name__ == '__main__':
    sys.exit(base.run('2917', True, root=os.path.join(HERE, '..')))
