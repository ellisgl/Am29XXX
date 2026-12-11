#!/usr/bin/env python3
"""Reference model for Am2968_CLK: the Am2968 model
(../../Am2968/tools/am2968_model.py) with clocked=True: outputs before each
CLK edge, then the edge loads the latches and steps the counters if RASI
fell.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2968', 'tools'))
import am2968_model as core  # noqa: E402

if __name__ == '__main__':
    sys.exit(core.main(sys.argv, clocked=True, name='am2968_clk'))
