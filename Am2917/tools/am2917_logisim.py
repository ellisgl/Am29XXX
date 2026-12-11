#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2917 (logisim/am2917.circ): the family
generator ../../Am2915/tools/am2915_logisim.py for part 2917.

Usage: LOGISIM_JAR=... am2917_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2915', 'tools'))
import am2915_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2917', False)


if __name__ == '__main__':
    sys.exit(base.run('2917', False, root=os.path.join(HERE, '..')))
