#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29517 (logisim/am29517.circ): the
Am29516's blocks (../../Am29516/tools/am29516_logisim.py) on one clock, with
the register enables ENX, ENY and ENP.

Usage: LOGISIM_JAR=... am29517_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29516', 'tools'))
import am29516_logisim as base  # noqa: E402
PINS_IN, PINS_OUT = base.PINS_IN['517'], base.PINS_OUT


def vectors(cycles=3000, seed=1):
    return base.vectors(cycles, seed, '517')


if __name__ == '__main__':
    sys.exit(base.run('517', HERE))
