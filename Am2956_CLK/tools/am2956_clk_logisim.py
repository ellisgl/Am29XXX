#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2956_CLK (logisim/am2956_clk.circ): the family
generator ../../Am2956/tools/am2956_logisim.py for part 2956, clocked.

Usage: LOGISIM_JAR=... am2956_clk_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2956', 'tools'))
import am2956_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2956', True)


if __name__ == '__main__':
    sys.exit(base.run('2956', True, root=os.path.join(HERE, '..')))
