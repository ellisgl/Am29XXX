#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2955 (logisim/am2955.circ): the family
generator ../../Am2954/tools/am2954_logisim.py for part 2955.

Usage: LOGISIM_JAR=... am2955_logisim.py [--no-test] [LINES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2954', 'tools'))
import am2954_logisim as base  # noqa: E402


def vectors(lines=3000, seed=1):
    return base.vectors(lines, seed, '2955', False)


if __name__ == '__main__':
    sys.exit(base.run('2955', False, root=os.path.join(HERE, '..')))
