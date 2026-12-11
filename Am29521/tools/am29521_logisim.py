#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29521 (logisim/am29521.circ): the
Am29520 generator (../../Am29520/tools/am29520_logisim.py) with part '521'.

Usage: LOGISIM_JAR=... am29521_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29520', 'tools'))
import am29520_logisim as base  # noqa: E402
PINS_IN, PINS_OUT = base.PINS_IN, base.PINS_OUT


def vectors(cycles=3000, seed=1):
    return base.vectors(cycles, seed, '521')


if __name__ == '__main__':
    sys.exit(base.run('521', root=os.path.join(HERE, '..')))
