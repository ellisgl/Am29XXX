#!/usr/bin/env python3
"""Reference model for Am2960_CLK: the Am2960 model
(../../Am2960/tools/am2960_model.py) in its clocked reading.

The same commands as the Am2960 model. check and ccheck run with 'clk',
which drops the moment between the latch-enable phases. The clocked part's
Diagnostic Latch output changes as soon as LE_DIAG opens, so nothing can act
on the old contents in between.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2960', 'tools'))
import am2960_model as core  # noqa: E402


def main(argv):
    argv = list(argv)
    if len(argv) > 1 and argv[1] in ('check', 'ccheck') and argv[-1] != 'clk':
        argv.append('clk')
    return core.main(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
