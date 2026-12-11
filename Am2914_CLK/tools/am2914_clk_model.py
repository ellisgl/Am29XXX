#!/usr/bin/env python3
"""Reference model for Am2914_CLK: the Am2914 model
(../../Am2914/tools/am2914_model.py), unchanged.

Line by line the two parts are the same: the model's latch state is the
value the latches hold at the end of a cycle, which Am2914_CLK keeps in a
flip-flop. They differ only for a request pulse that starts and ends
between two clock edges, which the testbenches do not make.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2914', 'tools'))
import am2914_model as core  # noqa: E402

if __name__ == '__main__':
    sys.exit(core.main(sys.argv))
