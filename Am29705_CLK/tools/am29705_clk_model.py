#!/usr/bin/env python3
"""Reference model for Am29705_CLK: the Am29705 model
(../../Am29705/tools/am29705_model.py), one CLK cycle per stimulus line.

Its settled-state reading fits the clocked part: the RAM writes and the
output registers load on the edge, and the trace is taken after it.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29705', 'tools'))
import am29705_model as core  # noqa: E402

if __name__ == '__main__':
    argv = sys.argv + (['am29705_clk'] if len(sys.argv) == 4 and sys.argv[1] == 'check' else [])
    sys.exit(core.main(argv))
