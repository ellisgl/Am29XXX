#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29C660_CLK, block level
(logisim/am29c660_clk.circ).

The Am29C660's blocks (../../Am29C660/tools/am29c660_logisim.py) with the
clocked latches of rtl/am29c660_clk_latch.v: Q = CLR ? 0 : LE ? D : R, and a
register R that loads Q on each CLK rise. Each model line is applied in the
testbench's steps (tb/tb_am29c660_clk.v) with CLK LOW, then a rising edge,
after which the outputs are checked against the model in its clocked reading.

Usage: LOGISIM_JAR=... am29c660_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29C660', 'tools'))
import am29c660_logisim as base  # noqa: E402
circ, model = base.circ, base.model


def build():
    p = circ.Project('am29c660_clk')
    base.top(p, 'am29c660_clk', 'Am29C660_CLK', True)
    return p


def vectors(cycles=3000, seed=1):
    chip = model.Slice(clocked=True)
    v = circ.Vectors([('CLK', 1)] + base.PINS_IN + base.PINS_OUT, seq=True)
    prev = base.pins(dict(DATA=0, CB=0, LE_IN=0, LE_OUT=0, LE_DIAG=0, CODE_ID=0, DIAG_MODE=0,
                          CORRECT=0, OE_BYTE_n=0, OE_SC_n=0))
    for s in base.stimulus(cycles, seed):
        new = base.pins(s)
        for row in base.steps(prev, new):
            v.row(dict(row, CLK=0))
        v.row(dict(new, CLK=0))
        v.row(dict(new, CLK=1, **base.expected(chip.step(s))))
        prev = new
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29c660_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
