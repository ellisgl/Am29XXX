#!/usr/bin/env python3
"""Reference model for Am29114_CLK: the Am29114 model
(../../Am29114/tools/am29114_model.py) in its clocked reading.

Line by line, the clocked part holds in CATCH what the latches hold at the end
of a cycle. Only a request pulse that starts and ends between two clock edges
differs: the Am29114 catches it, and Am29114_CLK does not see it. The clocked
model therefore ignores the INTA_n column (the pulse) and uses INTB_n.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29114', 'tools'))
import am29114_model as core  # noqa: E402

if __name__ == '__main__':
    sys.exit(core.main(sys.argv, clocked=True, name='am29114_clk'))
