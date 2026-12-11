#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29705 (logisim/am29705.circ), block level.

One subcircuit per RTL module (rtl/am29705_<unit>.v). The RAM is sixteen
4-bit registers with a high-level trigger, each enabled while both write
enables are LOW and the B address selects it, and two read muxes. The output
latches are 4-bit high-level registers on LE; A-LO LOW clears the A latch
through the register's asynchronous clear. Am29705_CLK
(../../Am29705_CLK/tools) has edge-triggered storage instead.

The test runs the reference model's random stimulus (tools/am29705_model.py
gen) in Logisim, three vector rows per line, in the order of
tb/tb_am29705.v: write off and the closing latch closed, then the addresses,
data and controls, then the write (outputs checked).

Usage: LOGISIM_JAR=... am29705_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29705_model as model  # noqa: E402

PINS_IN = [('A', 4), ('B', 4), ('D', 4), ('WE1_n', 1), ('WE2_n', 1), ('LE', 1), ('ALO_n', 1),
           ('OEA_n', 1), ('OEB_n', 1)]
PINS_OUT = [('YA', 4), ('YA_oe', 1), ('YB', 4), ('YB_oe', 1)]


def ram(p, clocked):
    name = 'am29705_clk_ram' if clocked else 'am29705_ram'
    c = p.circuit(name, '16 x 4 two-port RAM')
    if clocked:
        c.input('CLK')
    c.input('A', 4), c.input('B', 4), c.input('WE1_n'), c.input('WE2_n'), c.input('D', 4)
    c.output('QA', 4), c.output('QB', 4)
    we = c.NOR('WE1_n', 'WE2_n')
    words = []
    for w in range(16):
        q = 'M%d' % w
        c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='B', b=c.const(w, 4),
              eq='bsel%d' % w)
        sel = c.AND(we, 'bsel%d' % w)
        if clocked:
            c.add('Register', [('width', 4)], label='W%d' % w, q=q, d='D', clk='CLK', en=sel)
        else:
            c.add('Register', [('width', 4), ('trigger', 'high')], label='W%d' % w, q=q, d='D',
                  clk=sel)
        words.append(q)
    ra = c.mux('A', words, width=4, selw=4)
    rb = c.mux('B', words, width=4, selw=4)
    if clocked:                     # write-through: the value after the edge
        c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='A', b='B', eq='aeqb')
        c.mux(c.AND(we, 'aeqb'), [ra, 'D'], out='QA', width=4)
        c.mux(we, [rb, 'D'], out='QB', width=4)
    else:
        c.add('Buffer', [('width', 4)], out='QA', **{'in': ra})
        c.add('Buffer', [('width', 4)], out='QB', **{'in': rb})
    return c


def latch(p, port, clocked):
    if clocked:
        c = p.circuit('am29705_clk_register', 'output register')
        c.input('CLK'), c.input('LE'), c.input('CLR'), c.input('D', 4), c.output('Q', 4)
        c.add('Register', [('width', 4)], label='OUT', q='Q',
              d=c.mux('CLR', ['D', c.const(0, 4)], width=4), clk='CLK', en=c.OR('LE', 'CLR'))
        return c
    c = p.circuit('am29705_%s_latch' % port, '%s-port data latch' % port.upper())
    c.input('LE'), c.input('D', 4), c.output('Q', 4)
    kw = {}
    if port == 'a':
        c.input('ALO_n')
        kw['clr'] = c.NOT('ALO_n')
    c.add('Register', [('width', 4), ('trigger', 'high')], label='LAT', q='Q', d='D', clk='LE', **kw)
    return c


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    ins = ([('CLK', 1)] if clocked else []) + PINS_IN
    for n, w in ins:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    rk = dict(A='A', B='B', WE1_n='WE1_n', WE2_n='WE2_n', D='D', QA='qa', QB='qb')
    if clocked:
        rk['CLK'] = 'CLK'
        reg = latch(p, 'a', True)
        t.sub(ram(p, True), **rk)
        t.sub(reg, CLK='CLK', LE='LE', CLR=t.NOT('ALO_n'), D='qa', Q='YA')
        t.sub(reg, CLK='CLK', LE='LE', CLR=t.const(0), D='qb', Q='YB')
    else:
        t.sub(ram(p, False), **rk)
        t.sub(latch(p, 'a', False), LE='LE', ALO_n='ALO_n', D='qa', Q='YA')
        t.sub(latch(p, 'b', False), LE='LE', D='qb', Q='YB')
    t.NOT('OEA_n', out='YA_oe')
    t.NOT('OEB_n', out='YB_oe')
    return t


def build():
    p = circ.Project('am29705')
    top(p, 'am29705', 'Am29705', False)
    return p


def lines(cycles, seed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    return [dict(zip(model.FIELDS, (int(x, 16) for x in ln.split())))
            for ln in buf.getvalue().split('\n') if ln.strip()]


def expected(m, s):
    o = m.step(s)
    out = {k: o[k] for k in ('YA', 'YA_oe', 'YB', 'YB_oe')}
    for k, oe in (('YA', 'YA_oe'), ('YB', 'YB_oe')):
        if not out[oe]:
            out[k] = None
    return out


def vectors(cycles=3000, seed=1):
    m = model.Am29705()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = model.pins(LE=0, OEA_n=1, OEB_n=1)
    for s in lines(cycles, seed):
        out = expected(m, s)
        a = dict(prev, WE1_n=1, WE2_n=1, LE=prev['LE'] & s['LE'])
        b = dict(s, WE1_n=1, WE2_n=1)
        v.row(a), v.row(b), v.row(dict(s, **out))
        prev = s
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29705.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
