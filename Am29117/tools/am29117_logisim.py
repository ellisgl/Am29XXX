#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29117, block level
(logisim/am29117.circ).

As the RTL does, it is the Am29116 core (from
../../Am29116/tools/am29116_logisim.py, decoder ROMs included) with the
Am29117's own data latch on the separate D port and a Y output enable.

The test runs the reference model (tools/am29117_model.py: the Am29116 model
fed from D) on its random stimulus, two rows per cycle. Y is not checked
where the model leaves it undefined; nothing stores it then, as the latch
takes D.

Needs iverilog and vvp (for the decoder tables) as well as LOGISIM_JAR and java.

Usage: LOGISIM_JAR=... am29117_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29116', 'tools'))
import am29116_logisim as base  # noqa: E402
circ, model = base.circ, base.model


def dle(p):
    c = p.circuit('am29117_dle', 'dle')
    c.input('CP'), c.input('DLE'), c.input('D', 16), c.output('Q', 16)
    c.add('Register', [('width', 16)], label='HELD', q='held', d='D', clk='CP', en='DLE')
    c.mux('DLE', ['held', 'D'], out='Q', width=16)
    return c


PINS_IN = [('I', 16), ('IEN_n', 1), ('SRE_n', 1), ('DLE', 1), ('OEy_n', 1), ('OEt', 1),
           ('CP', 1), ('D', 16), ('Tin', 4)]
PINS_OUT = [('Tout', 4), ('Yout', 16), ('Y_oe', 1), ('CT', 1)]


def build():
    p = circ.Project('am29117')
    t = p.circuit('am29117', 'Am29117')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(dle(p), CP='CP', DLE='DLE', D='D', Q='d_q')
    t.sub(base.core(p), I='I', IEN_n='IEN_n', SRE_n='SRE_n', OEt='OEt', CP='CP', Tin='Tin',
          DLATCH='d_q', Tout='Tout', YBUS='Yout', CT='CT')
    t.NOT('OEy_n', out='Y_oe')
    return p


def vectors(cycles=4000, seed=1):
    m = model.Am29116()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    names = ('I', 'IEN_n', 'SRE_n', 'DLE', 'OEy_n', 'OEt', 'D', 'Tin')
    for line in base.stimulus(cycles, seed):
        vals = [int(x, 16) for x in line.split()]
        s = dict(zip(names, vals))
        # The D port into the latch: the base model's Yin with OEy HIGH.
        y, ct, tout = m.step(s['I'], s['IEN_n'], s['SRE_n'], s['DLE'], 1, s['OEt'], s['D'],
                             s['Tin'])
        exp = dict(CT=ct, Tout=tout, Y_oe=1 - s['OEy_n'])
        if y is not None:
            exp['Yout'] = y
        v.row(dict(s, CP=0, **exp))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29117.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
