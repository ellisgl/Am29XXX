#!/usr/bin/env python3
"""Reference model for the Am29517: the Am29516/517 model
(../../Am29516/tools/am29516_model.py) for the one-clock part.

Usage:
    am29517_model.py selftest
    am29517_model.py gen <cycles> <seed>
    am29517_model.py check <stim> <trace>
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29516', 'tools'))
import am29516_model as core  # noqa: E402

if __name__ == '__main__':
    argv = sys.argv + (['517'] if len(sys.argv) > 1 and sys.argv[1] in ('gen', 'check') else [])
    sys.exit(core.main(argv))
