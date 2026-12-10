#!/usr/bin/env python3
"""Reference model for Am29338_CLK: the Am29338 model
(../../Am29338/tools/am29338_model.py), one CLK edge per stimulus line.

gen and check run with 'clk': every line pulses the clock (QP = DQP = 1),
and the "mid" sample (the base part's RAM written while QCLK is LOW) is not
checked, because the clocked part writes on the edge. cgen and ccheck are
the Am29338's (the cascade is already one clock per line).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29338', 'tools'))
import am29338_model as core  # noqa: E402


def main(argv):
    argv = list(argv)
    if len(argv) > 1 and argv[1] in ('gen', 'check') and argv[-1] != 'clk':
        argv.append('clk')
    return core.main(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
