#!/usr/bin/env python3
"""Reference model of the Am2911A microprogram sequencer slice.

The Am2911A is the Am2909A with the OR inputs removed and R tied to D
(datasheet: "an identical circuit to the Am2909A, except..."), so this wraps
../../Am2909/tools/am2909_model.py in its 2911 mode: the generator ties OR to
0 and R to D. The checker and selftest are the Am2909's.

Usage:
    am2911_model.py selftest
    am2911_model.py gen CYCLES SEED > stim.txt
    am2911_model.py check stim.txt trace.txt

Stimulus and trace formats are the Am2909's (tb/tb_am2911.v ignores the R and
ORI fields, which the generator sets to D and 0).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2909', 'tools'))
import am2909_model  # noqa: E402

if __name__ == '__main__':
    am2909_model.PART = 'am2911'
    argv = list(sys.argv)
    if len(argv) > 1 and argv[1] == 'gen':
        argv.append('2911')
    sys.exit(am2909_model.main(argv))
