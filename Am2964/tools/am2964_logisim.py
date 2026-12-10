#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2964B, gate level (logisim/am2964.circ).

One subcircuit per RTL module (rtl/am2964_<unit>.v). The transparent address
latches are registers with a high-level trigger (open while LE is HIGH); the
refresh counter is a register clocked by the end of each refresh RAS cycle
(the rise of RFSH_n | RASI_n), cleared asynchronously by CLR_n.

The chip has no clock, so each test vector row is one settled input state;
rows are run in sequence against the reference model's random stimulus
(tools/am2964_model.py gen).

Usage: LOGISIM_JAR=... am2964_logisim.py [--no-test] [ROWS [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2964_model as model  # noqa: E402


def latch(p, w):
    c = p.circuit('am2964_latch%d' % w, 'latch %d' % w)
    c.input('LE'), c.input('D', w), c.output('Q', w)
    c.add('Register', [('width', w), ('trigger', 'high')], label='LATCH', q='Q', d='D', clk='LE')
    return c


def refresh_counter(p):
    c = p.circuit('am2964_refresh_counter', 'refresh_counter')
    c.input('RFSH_n'), c.input('RASI_n'), c.input('CLR_n'), c.output('CNT', 8)
    c.OR('RFSH_n', 'RASI_n', out='RFC')         # LOW while a refresh RAS cycle runs
    nxt = c.tmp('nxt')
    c.add('Adder', [('width', 8)], a='CNT', b=c.const(1, 8), out=nxt)
    c.add('Register', [('width', 8)], label='CNT', q='CNT', d=nxt, clk='RFC',
          clr=c.NOT('CLR_n'))
    return c


def refresh_address(p):
    c = p.circuit('am2964_refresh_address', 'refresh_address')
    c.input('CNT', 8), c.input('TC128'), c.output('RADDR', 8), c.output('TC_n')
    c.NOT('CNT', out='RADDR', width=8)
    r = c.split('RADDR', 8)
    c.NOR(*r[:7], out='Z7')                     # RADDR[6:0] = 0
    c.expr('~(Z7 & ~%s | TC128 & Z7)' % r[7], out='TC_n')
    return c


def address_mux(p):
    c = p.circuit('am2964_address_mux', 'address_mux')
    c.input('ROW', 8), c.input('COL', 8), c.input('RADDR', 8), c.input('MSEL'), c.input('RFSH_n')
    c.output('Q', 8)
    addr = c.mux('MSEL', ['COL', 'ROW'], width=8)
    c.mux('RFSH_n', ['RADDR', addr], out='Q', width=8)
    return c


def ras_decode(p):
    c = p.circuit('am2964_ras_decode', 'ras_decode')
    c.input('BANK', 2), c.input('RASI_n'), c.input('RFSH_n'), c.output('RAS_n', 4)
    c.add('Decoder', [('select', 2)], sel='BANK', **{'out%d' % k: 'b%d' % k for k in range(4)})
    # Refresh: all four follow RASI; else only the selected bank's.
    outs = [c.expr('RASI_n | RFSH_n & ~b%d' % k) for k in range(4)]
    c.join(outs, [1] * 4, out='RAS_n')
    return c


def cas_buffer(p):
    c = p.circuit('am2964_cas_buffer', 'cas_buffer')
    c.input('CASI_n'), c.input('RFSH_n'), c.output('CASO_n')
    c.expr('~RFSH_n | CASI_n', out='CASO_n')
    return c


def core(p):
    c = p.circuit('am2964_core', 'core')
    for n, w in (('row', 8), ('col', 8), ('bank', 2), ('cnt', 8), ('MSEL', 1), ('RFSH_n', 1),
                 ('RASI_n', 1), ('CASI_n', 1), ('TC128', 1)):
        c.input(n, w)
    for n, w in (('Q', 8), ('RAS_n', 4), ('CASO_n', 1), ('TC_n', 1)):
        c.output(n, w)
    c.sub(refresh_address(p), CNT='cnt', TC128='TC128', RADDR='raddr', TC_n='TC_n')
    c.sub(address_mux(p), ROW='row', COL='col', RADDR='raddr', MSEL='MSEL', RFSH_n='RFSH_n',
          Q='Q')
    c.sub(ras_decode(p), BANK='bank', RASI_n='RASI_n', RFSH_n='RFSH_n', RAS_n='RAS_n')
    c.sub(cas_buffer(p), CASI_n='CASI_n', RFSH_n='RFSH_n', CASO_n='CASO_n')
    return c


PINS_IN = [('A', 16), ('RSEL', 2), ('LE', 1), ('MSEL', 1), ('RFSH_n', 1), ('RASI_n', 1),
           ('CASI_n', 1), ('CLR_n', 1), ('TC128', 1)]
PINS_OUT = [('Q', 8), ('RAS_n', 4), ('CASO_n', 1), ('TC_n', 1)]


def build():
    p = circ.Project('am2964')
    top = p.circuit('am2964', 'Am2964B')
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    lo, hi = top.bits('A', 16, [(0, 7), (8, 15)])
    l8 = latch(p, 8)
    top.sub(l8, LE='LE', D=lo, Q='row')
    top.sub(l8, LE='LE', D=hi, Q='col')
    top.sub(latch(p, 2), LE='LE', D='RSEL', Q='bank')
    top.sub(refresh_counter(p), RFSH_n='RFSH_n', RASI_n='RASI_n', CLR_n='CLR_n', CNT='cnt')
    top.sub(core(p), row='row', col='col', bank='bank', cnt='cnt', MSEL='MSEL',
            RFSH_n='RFSH_n', RASI_n='RASI_n', CASI_n='CASI_n', TC128='TC128',
            Q='Q', RAS_n='RAS_n', CASO_n='CASO_n', TC_n='TC_n')
    return p


def vectors(rows=6000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(rows, seed)
    m = model.DMC()
    names = [n for n, _ in PINS_IN]
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    # Logisim starts every pin at 0; begin as the model does: strobes HIGH,
    # refresh counter cleared.
    v.row(dict(A=0, RSEL=0, LE=0, MSEL=0, RFSH_n=1, RASI_n=1, CASI_n=1, CLR_n=0, TC128=0))
    for line in buf.getvalue().split('\n')[:-1]:
        vals = [int(x, 16) for x in line.split()]
        o = m.step(*vals)
        v.row(dict(zip(names, vals), Q=o['Q'], RAS_n=o['RAS_n'], CASO_n=o['CASO_n'],
                   TC_n=o['TC_n']))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    rows = int(args[0]) if args else 6000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2964.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(rows, seed)))
