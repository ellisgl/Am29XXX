#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2968_CLK (logisim/am2968_clk.circ): the
Am2968 generator (../../Am2968/tools/am2968_logisim.py) with clocked=True.

Usage: LOGISIM_JAR=... am2968_clk_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2968', 'tools'))
import am2968_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, clocked=True)


if __name__ == '__main__':
    sys.exit(base.run('am2968_clk', clocked=True, root=os.path.join(HERE, '..')))
