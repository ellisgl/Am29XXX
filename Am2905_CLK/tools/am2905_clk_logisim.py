#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2905_CLK (logisim/am2905_clk.circ): the family
generator ../../Am2905/tools/am2905_logisim.py for part 2905, clocked.

Usage: LOGISIM_JAR=... am2905_clk_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2905', 'tools'))
import am2905_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2905', True)


if __name__ == '__main__':
    sys.exit(base.run('2905', True, root=os.path.join(HERE, '..')))
