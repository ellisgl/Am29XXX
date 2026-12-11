#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2968 (logisim/am2968.circ), and with
clocked=True for Am2968_CLK (../../Am2968_CLK/tools/am2968_clk_logisim.py).

One subcircuit per RTL module: the input latches (high-trigger registers on
LE), the refresh counters (registers on RASI's falling edge; on CLK with a
RASI edge detector in Am2968_CLK), the address mux and the RAS and CAS
decoders. The test runs the model's random stimulus (from the power-up
state), four rows per line for the Am2968 in the testbench's order (closing
LE, the other inputs, opening LE, then RASI with the outputs checked) and two
for Am2968_CLK.

Usage: LOGISIM_JAR=... am2968_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2968_model as model  # noqa: E402

PINS_IN = [('A', 18), ('SEL', 2), ('LE', 1), ('MSEL', 1), ('CS_n', 1), ('OE_n', 1), ('MC', 2),
           ('RASI', 1), ('CASI', 1)]
PINS_OUT = [('Q', 9), ('RAS_n', 4), ('CAS_n', 4), ('OUT_oe', 1)]


def latches(p, clocked):
    c = p.circuit('am2968_clk_address_register' if clocked else 'am2968_address_latch',
                  'input registers' if clocked else 'input latches')
    c.input('LE'), c.input('A', 18), c.input('SEL', 2)
    c.output('ROW', 9), c.output('COL', 9), c.output('BANK', 2)
    lo, hi = c.bits('A', 18, [(0, 8), (9, 17)])
    for q, d, w in (('ROW', lo, 9), ('COL', hi, 9), ('BANK', 'SEL', 2)):
        if clocked:
            c.add('Register', [('width', w)], label=q, q=q, d=d, clk='CLK', en='LE')
        else:
            c.add('Register', [('width', w), ('trigger', 'high')], label=q, q=q, d=d, clk='LE')
    if clocked:
        c.input('CLK')
    return c


def counters(p, clocked):
    c = p.circuit('am2968_clk_refresh_counter' if clocked else 'am2968_refresh_counter',
                  'refresh counters')
    c.input('MC', 2)
    c.output('ROW', 9), c.output('COL', 9), c.output('BANK', 2)
    r1, c1, b1 = c.tmp('r1'), c.tmp('c1'), c.tmp('b1')
    c.add('Adder', [('width', 9)], a='ROW', b=c.const(1, 9), out=r1)
    c.add('Adder', [('width', 9)], a='COL', b=c.const(1, 9), out=c1)
    c.add('Adder', [('width', 2)], a='BANK', b=c.const(1, 2), out=b1)
    re = c.AND(*c.split('ROW', 9))
    ce = c.AND(*c.split('COL', 9))
    z9, z2 = c.const(0, 9), c.const(0, 2)
    col_n = c.mux(re, ['COL', c1], width=9)
    bank_n = c.mux(c.AND(re, ce), ['BANK', b1], width=2)
    nxt = {'ROW': (c.mux('MC', [r1, r1, 'ROW', z9], width=9), 9),
           'COL': (c.mux('MC', ['COL', col_n, 'COL', z9], width=9), 9),
           'BANK': (c.mux('MC', ['BANK', bank_n, 'BANK', z2], width=2), 2)}
    for q, (d, w) in nxt.items():
        if clocked:
            c.add('Register', [('width', w)], label=q, q=q, d=d, clk='CLK', en='FALL')
        else:
            c.add('Register', [('width', w), ('trigger', 'falling')], label=q, q=q, d=d,
                  clk='RASI')
    if clocked:
        c.input('CLK'), c.input('FALL')
    else:
        c.input('RASI')
    return c


def ras_edge(p):
    c = p.circuit('am2968_clk_ras_edge', 'RASI edge')
    c.input('CLK'), c.input('RASI'), c.output('FALL')
    c.add('Register', [('width', 1)], label='RASI_Q', q='rq', d='RASI', clk='CLK')
    c.AND('rq', c.NOT('RASI'), out='FALL')
    return c


def address_mux(p):
    c = p.circuit('am2968_address_mux', 'address mux')
    c.input('CS_n'), c.input('MC', 2), c.input('MSEL')
    for n in ('ROW_L', 'COL_L', 'ROW_C', 'COL_C'):
        c.input(n, 9)
    c.output('Q', 9)
    z = c.const(0, 9)
    rw = c.mux('CS_n', [c.mux('MSEL', ['ROW_L', 'COL_L'], width=9), z], width=9)
    c.mux('MC', ['ROW_C', c.mux('MSEL', ['ROW_C', 'COL_C'], width=9), rw, z], out='Q', width=9)
    return c


def dec(c, b):
    return c.mux(b, [c.const(0b1110, 4), c.const(0b1101, 4), c.const(0b1011, 4),
                     c.const(0b0111, 4)], width=4)


def ras_decoder(p):
    c = p.circuit('am2968_ras_decoder', 'RAS decoder')
    c.input('RASI'), c.input('CS_n'), c.input('MC', 2), c.input('BANK', 2), c.output('RAS_n', 4)
    f, z = c.const(0xF, 4), c.const(0, 4)
    rw = c.mux('CS_n', [dec(c, 'BANK'), f], width=4)
    c.mux('RASI', [f, c.mux('MC', [z, z, rw, z], width=4)], out='RAS_n', width=4)
    return c


def cas_decoder(p):
    c = p.circuit('am2968_cas_decoder', 'CAS decoder')
    c.input('CASI'), c.input('CS_n'), c.input('MC', 2), c.input('BANK_L', 2), c.input('BANK_C', 2)
    c.output('CAS_n', 4)
    f = c.const(0xF, 4)
    rw = c.mux('CS_n', [dec(c, 'BANK_L'), f], width=4)
    c.mux('CASI', [f, c.mux('MC', [f, dec(c, 'BANK_C'), rw, f], width=4)], out='CAS_n', width=4)
    return c


def build(name='am2968', clocked=False):
    p = circ.Project(name)
    t = p.circuit(name, 'Am2968' + ('_CLK' if clocked else ''))
    if clocked:
        t.input('CLK')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    kw = {'CLK': 'CLK'} if clocked else {}
    t.sub(latches(p, clocked), LE='LE', A='A', SEL='SEL', ROW='row_l', COL='col_l',
          BANK='bank_l', **kw)
    if clocked:
        t.sub(ras_edge(p), CLK='CLK', RASI='RASI', FALL='fall')
        t.sub(counters(p, True), CLK='CLK', FALL='fall', MC='MC', ROW='row_c', COL='col_c',
              BANK='bank_c')
    else:
        t.sub(counters(p, False), RASI='RASI', MC='MC', ROW='row_c', COL='col_c', BANK='bank_c')
    t.sub(address_mux(p), CS_n='CS_n', MC='MC', MSEL='MSEL', ROW_L='row_l', COL_L='col_l',
          ROW_C='row_c', COL_C='col_c', Q='Q')
    t.sub(ras_decoder(p), RASI='RASI', CS_n='CS_n', MC='MC', BANK='bank_l', RAS_n='RAS_n')
    t.sub(cas_decoder(p), CASI='CASI', CS_n='CS_n', MC='MC', BANK_L='bank_l', BANK_C='bank_c',
          CAS_n='CAS_n')
    t.NOT('OE_n', out='OUT_oe')
    return p


def vectors(lines=3000, seed=1, clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    m = model.Am2968(clocked)
    cols = ([('CLK', 1)] if clocked else []) + PINS_IN + PINS_OUT
    v = circ.Vectors(cols, seq=True)
    prev = model.pins()
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        if clocked:
            v.row(dict(s, CLK=0, **out))
            v.row(dict(s, CLK=1))
            continue
        le = prev['LE'] & s['LE']
        v.row(dict(prev, LE=le))
        v.row(dict(s, LE=le, RASI=prev['RASI']))
        v.row(dict(s, RASI=prev['RASI']))
        v.row(dict(s, **out))
        prev = s
    return v


def run(name='am2968', clocked=False, root=None):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = root or os.path.join(HERE, '..')
    return circ.main(lambda: build(name, clocked), os.path.join(root, 'logisim', name + '.circ'),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(lines, seed, clocked))


if __name__ == '__main__':
    sys.exit(run())
