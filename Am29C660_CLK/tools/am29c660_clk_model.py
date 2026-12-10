#!/usr/bin/env python3
"""Reference model for Am29C660_CLK: the Am29C660 model
(../../Am29C660/tools/am29c660_model.py), one CLK edge per line.

check runs with 'clk': the clocked part's storage only changes at the edge,
so the latch part's in-between Initialize clear (while the testbench steps
through a line) does not apply. cgen/ccheck are the Am29C660's: the 64-bit
test is checked as words.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29C660', 'tools'))
import am29c660_model as core  # noqa: E402


def main(argv):
    argv = list(argv)
    if len(argv) > 1 and argv[1] == 'check' and argv[-1] != 'clk':
        argv.append('clk')
    return core.main(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
