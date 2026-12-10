#!/usr/bin/env python3
"""Logisim Evolution circuit for Am2964_CLK, block level
(logisim/am2964_clk.circ).

The Am2964's core (../../Am2964/tools/am2964_logisim.py) with the clocked
blocks of rtl/am2964_clk_*.v: latches Q = LE ? D : R with R loading Q on each
CLK rise, and a refresh counter that counts the rise of RFSH_n | RASI_n as
seen at a CLK edge (synchronous clear). The test runs the Am2964 model, one
stimulus line per cycle, checking the outputs after each rising edge.

Usage: LOGISIM_JAR=... am2964_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2964', 'tools'))
import am2964_logisim as base  # noqa: E402
circ, model = base.circ, base.model


def clk_latch(p, w):
    c = p.circuit('am2964_clk_latch%d' % w, 'latch %d' % w)
    c.input('CLK'), c.input('LE'), c.input('D', w), c.output('Q', w)
    c.add('Register', [('width', w)], label='R', q='R', d='Q', clk='CLK')
    c.mux('LE', ['R', 'D'], out='Q', width=w)
    return c


def clk_refresh_counter(p):
    c = p.circuit('am2964_clk_refresh_counter', 'refresh_counter')
    c.input('CLK'), c.input('RFSH_n'), c.input('RASI_n'), c.input('CLR_n'), c.output('CNT', 8)
    c.OR('RFSH_n', 'RASI_n', out='RFC')
    c.add('Register', [('width', 1)], label='RFC_R', q='RFC_R', d='RFC', clk='CLK')
    nxt = c.tmp('nxt')
    c.add('Adder', [('width', 8)], a='CNT', b=c.const(1, 8), out=nxt)
    rise = c.expr('RFC & ~RFC_R')
    v = c.mux(rise, ['CNT', nxt], width=8)
    v = c.mux('CLR_n', [c.const(0, 8), v], width=8)
    c.add('Register', [('width', 8)], label='CNT', q='CNT', d=v, clk='CLK')
    return c


def build():
    p = circ.Project('am2964_clk')
    t = p.circuit('am2964_clk', 'Am2964_CLK')
    t.input('CLK')
    for n, w in base.PINS_IN:
        t.input(n, w)
    for n, w in base.PINS_OUT:
        t.output(n, w)
    lo, hi = t.bits('A', 16, [(0, 7), (8, 15)])
    l8 = clk_latch(p, 8)
    t.sub(l8, CLK='CLK', LE='LE', D=lo, Q='row')
    t.sub(l8, CLK='CLK', LE='LE', D=hi, Q='col')
    t.sub(clk_latch(p, 2), CLK='CLK', LE='LE', D='RSEL', Q='bank')
    t.sub(clk_refresh_counter(p), CLK='CLK', RFSH_n='RFSH_n', RASI_n='RASI_n', CLR_n='CLR_n',
          CNT='cnt')
    t.sub(base.core(p), row='row', col='col', bank='bank', cnt='cnt', MSEL='MSEL',
          RFSH_n='RFSH_n', RASI_n='RASI_n', CASI_n='CASI_n', TC128='TC128',
          Q='Q', RAS_n='RAS_n', CASO_n='CASO_n', TC_n='TC_n')
    return p


def vectors(cycles=6000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.DMC()
    names = [n for n, _ in base.PINS_IN]
    v = circ.Vectors([('CLK', 1)] + base.PINS_IN + base.PINS_OUT, seq=True)
    # Start as the model does: strobes HIGH (no refresh edge pending),
    # counter cleared.
    reset = dict(A=0, RSEL=0, LE=0, MSEL=0, RFSH_n=1, RASI_n=1, CASI_n=1, CLR_n=0, TC128=0)
    v.row(dict(reset, CLK=0))
    v.row(dict(reset, CLK=1))
    for line in buf.getvalue().split('\n')[:-1]:
        vals = [int(x, 16) for x in line.split()]
        o = m.step(*vals)
        s = dict(zip(names, vals))
        v.row(dict(s, CLK=0))
        v.row(dict(s, CLK=1, Q=o['Q'], RAS_n=o['RAS_n'], CASO_n=o['CASO_n'], TC_n=o['TC_n']))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 6000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2964_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
