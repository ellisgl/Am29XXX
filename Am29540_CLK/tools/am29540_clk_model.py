#!/usr/bin/env python3
"""Reference model for Am29540_CLK: the Am29540 model
(../../Am29540/tools/am29540_model.py) with clocked=True, where a strobed
length or type is loaded on the CP edge and used from the next line on.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29540', 'tools'))
import am29540_model as core  # noqa: E402

if __name__ == '__main__':
    sys.exit(core.main(sys.argv, clocked=True, name='am29540_clk'))
