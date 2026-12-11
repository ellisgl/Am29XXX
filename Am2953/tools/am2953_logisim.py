#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2953 (logisim/am2953.circ): the family
generator ../../Am2950/tools/am2950_logisim.py for part 2953.

Usage: LOGISIM_JAR=... am2953_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2950', 'tools'))
import am2950_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2953', False)


if __name__ == '__main__':
    sys.exit(base.run('2953', False, root=os.path.join(HERE, '..')))
