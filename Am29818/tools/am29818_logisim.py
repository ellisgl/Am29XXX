#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29818 (logisim/am29818.circ), block level.

One subcircuit per RTL module (rtl/am29818_<unit>.v): the shadow register
(shift / load from Y / hold on DCLK, and the SDO mux), the D-port output
enable flip-flop, the pipeline input mux and the pipeline register on PCLK.
The test runs the reference model's random stimulus (tools/am29818_model.py
gen): per line, outputs checked with both clocks LOW, then the line's DCLK
and PCLK edges together.

Usage: LOGISIM_JAR=... am29818_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29818_model as model  # noqa: E402


def shadow_register(p):
    c = p.circuit('am29818_shadow_register', 'shadow register')
    c.input('DCLK'), c.input('MODE'), c.input('SDI'), c.input('Y', 8)
    c.output('S', 8), c.output('SDO')
    lo7, s7 = c.bits('S', 8, [(0, 6), (7, 7)])
    shift = c.join(['SDI', lo7], [1, 7])
    c.add('Register', [('width', 8)], label='SHADOW', q='S', d=c.mux('MODE', [shift, 'Y'], width=8),
          clk='DCLK', en=c.NAND('MODE', 'SDI'))            # hold: DCLK gated off
    c.mux('MODE', [s7, 'SDI'], out='SDO')
    return c


def output_enable(p):
    c = p.circuit('am29818_output_enable', 'D output enable')
    c.input('DCLK'), c.input('MODE'), c.input('SDI'), c.output('DOE')
    c.add('Register', [('width', 1)], label='DOEF', q='DOE', d=c.AND('MODE', 'SDI'), clk='DCLK')
    return c


def pipeline_mux(p):
    c = p.circuit('am29818_pipeline_mux', 'pipeline input mux')
    c.input('MODE'), c.input('D', 8), c.input('S', 8), c.output('PD', 8)
    c.mux('MODE', ['D', 'S'], out='PD', width=8)
    return c


def pipeline_register(p):
    c = p.circuit('am29818_pipeline_register', 'pipeline register')
    c.input('PCLK'), c.input('PD', 8), c.output('P', 8)
    c.add('Register', [('width', 8)], label='PIPE', q='P', d='PD', clk='PCLK')
    return c


PINS_IN = [('DCLK', 1), ('PCLK', 1), ('MODE', 1), ('SDI', 1), ('OEY_n', 1), ('D_in', 8),
           ('Y_in', 8)]
PINS_OUT = [('SDO', 1), ('D_out', 8), ('D_oe', 1), ('Y_out', 8), ('Y_oe', 1)]


def build():
    p = circ.Project('am29818')
    t = p.circuit('am29818', 'Am29818')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.NOT('OEY_n', out='Y_oe')
    d = t.mux('D_oe', ['D_in', 's'], width=8)
    y = t.mux('Y_oe', ['Y_in', 'p'], width=8)
    t.sub(shadow_register(p), DCLK='DCLK', MODE='MODE', SDI='SDI', Y=y, S='s', SDO='SDO')
    t.sub(output_enable(p), DCLK='DCLK', MODE='MODE', SDI='SDI', DOE='D_oe')
    t.sub(pipeline_mux(p), MODE='MODE', D=d, S='s', PD='pd')
    t.sub(pipeline_register(p), PCLK='PCLK', PD='pd', P='p')
    t.add('Buffer', [('width', 8)], out='D_out', **{'in': 's'})
    t.add('Buffer', [('width', 8)], out='Y_out', **{'in': 'p'})
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am29818()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        pins = {k: s[k] for k in model.FIELDS if k not in ('DCK', 'PCK')}
        v.row(dict(pins, DCLK=0, PCLK=0, **out))
        v.row(dict(pins, DCLK=s['DCK'], PCLK=s['PCK']))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29818.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
