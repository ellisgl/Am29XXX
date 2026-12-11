#!/usr/bin/env python3
"""Reference model for the Am29521: the Am29520 model
(../../Am29520/tools/am29520_model.py) with part '521'.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29520', 'tools'))
import am29520_model as core  # noqa: E402

if __name__ == '__main__':
    argv = list(sys.argv)
    if len(argv) > 1 and argv[1] in ('selftest', 'check'):
        argv.append('521')
    sys.exit(core.main(argv))
