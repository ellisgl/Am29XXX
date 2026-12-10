#!/usr/bin/env python3
"""Reference model for Am2964_CLK: the Am2964 model
(../../Am2964/tools/am2964_model.py), unchanged.

Sampled after each clock edge, the clocked part matches the asynchronous
part's step-by-step behavior exactly, so no clocked reading is needed.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2964', 'tools'))
import am2964_model as core  # noqa: E402

if __name__ == '__main__':
    sys.exit(core.main(sys.argv))
