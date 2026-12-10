#!/usr/bin/env python3
"""Reference model for Am29334_CLK: the Am29334 model
(../../Am29334/tools/am29334_model.py), one stimulus line per CLK cycle.

The Am29334 model already settles each line as one whole cycle (addresses
selected, bytes written, latch loaded while LE is HIGH), which is what one
rising edge of the clocked part does.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29334', 'tools'))
import am29334_model as core  # noqa: E402


def main(argv):
    argv = list(argv)
    if len(argv) > 1 and argv[1] == 'check' and len(argv) == 4:
        argv.append('am29334_clk')
    return core.main(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
