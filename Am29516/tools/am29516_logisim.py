#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29516 (logisim/am29516.circ), block
level; Am29517 (../../Am29517/tools) builds the same blocks on one clock.

One subcircuit per RTL module (rtl/am29516_<unit>.v). The array is a 32-bit
Logisim multiplier on operands extended by their mode bits (the low 32 bits
of the product are exact for every mode), an adder for the rounding, and the
FA format mux. The round register keeps the RTL's two flip-flops and "last
loaded" pair, since the Am29516 loads it from either of two clocks.

The test runs the reference model's random stimulus (tools/am29516_model.py
gen): per line, outputs checked with the clocks LOW, then the line's edges.

Usage: LOGISIM_JAR=... am29516_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29516_model as model  # noqa: E402

COMMON_IN = [('X', 16), ('XM', 1), ('Y_in', 16), ('YM', 1), ('RND', 1), ('FA', 1), ('FT', 1),
             ('MSPSEL', 1), ('OEP_n', 1), ('OEL_n', 1)]
PINS_IN = {'516': [('CLKX', 1), ('CLKY', 1), ('CLKM', 1), ('CLKL', 1)] + COMMON_IN,
           '517': [('CLK', 1), ('ENX_n', 1), ('ENY_n', 1), ('ENP_n', 1)] + COMMON_IN}
PINS_OUT = [('P', 16), ('P_oe', 1), ('Y_out', 16), ('Y_oe', 1)]


def input_register(p):
    c = p.circuit('am29516_input_register', 'input register')
    c.input('CLK'), c.input('EN'), c.input('D', 16), c.input('M'), c.output('Q', 16), c.output('QM')
    c.add('Register', [('width', 17)], label='IN', q='r', d=c.join(['D', 'M'], [16, 1]),
          clk='CLK', en='EN')
    q, m = c.bits('r', 17, [(0, 15), (16, 16)])
    c.add('Buffer', [('width', 16)], out='Q', **{'in': q})
    c.add('Buffer', [('width', 1)], out='QM', **{'in': m})
    return c


def round_register(p):
    c = p.circuit('am29516_round_register', 'round register')
    for n in ('CLKX', 'ENX', 'CLKY', 'ENY', 'RND'):
        c.input(n)
    c.output('Q')
    c.add('Register', [('width', 1)], label='QX', q='qx', d='RND', clk='CLKX', en='ENX')
    c.add('Register', [('width', 1)], label='TX', q='tx', d=c.NOT('ty'), clk='CLKX', en='ENX')
    c.add('Register', [('width', 1)], label='QY', q='qy', d='RND', clk='CLKY', en='ENY')
    c.add('Register', [('width', 1)], label='TY', q='ty', d='tx', clk='CLKY', en='ENY')
    c.mux(c.XOR('tx', 'ty'), ['qy', 'qx'], out='Q')
    return c


def multiplier_array(p):
    c = p.circuit('am29516_multiplier_array', 'multiplier array')
    c.input('X', 16), c.input('XM'), c.input('Y', 16), c.input('YM'), c.input('RND'), c.input('FA')
    c.output('MSP', 16), c.output('LSP', 16)
    ext = []
    for v, m in (('X', 'XM'), ('Y', 'YM')):
        s = c.AND(m, c.bit(v, 16, 15))
        ext.append(c.join([v] + [s] * 16, [16] + [1] * 16))
    c.add('Multiplier', [('width', 32)], a=ext[0], b=ext[1], out='prod')
    half = c.mux('FA', [c.const(0x4000, 32), c.const(0x8000, 32)], width=32)
    c.add('Adder', [('width', 32)], a='prod', b=c.AND(half, c.join(['RND'] * 32, [1] * 32),
                                                        width=32), out='p')
    hi, lo, mid, lo15, s31 = c.bits('p', 32, [(16, 31), (0, 15), (15, 30), (0, 14), (31, 31)])
    c.mux('FA', [mid, hi], out='MSP', width=16)
    c.mux('FA', [c.join([lo15, s31], [15, 1]), lo], out='LSP', width=16)
    return c


def product_register(p):
    c = p.circuit('am29516_product_register', 'product register')
    c.input('CLK'), c.input('EN'), c.input('FT'), c.input('D', 16), c.output('Q', 16)
    c.add('Register', [('width', 16)], label='PR', q='r', d='D', clk='CLK', en='EN')
    c.mux('FT', ['r', 'D'], out='Q', width=16)
    return c


def output_mux(p):
    c = p.circuit('am29516_output_mux', 'output mux')
    c.input('MSP', 16), c.input('LSP', 16), c.input('MSPSEL'), c.input('OEP_n'), c.input('OEL_n')
    c.output('P', 16), c.output('P_oe'), c.output('Y_out', 16), c.output('Y_oe')
    c.mux('MSPSEL', ['MSP', 'LSP'], out='P', width=16)
    c.NOT('OEP_n', out='P_oe')
    c.add('Buffer', [('width', 16)], out='Y_out', **{'in': 'LSP'})
    c.NOT('OEL_n', out='Y_oe')
    return c


def core(p):
    c = p.circuit('am29516_core', 'core')
    for n in ('CLKX', 'ENX', 'CLKY', 'ENY', 'CLKM', 'ENM', 'CLKL', 'ENL'):
        c.input(n)
    for n, w in COMMON_IN:
        c.input(n, w)
    for n, w in PINS_OUT:
        c.output(n, w)
    y = c.mux('Y_oe', ['Y_in', 'Y_out'], width=16)
    ir = input_register(p)
    c.sub(ir, CLK='CLKX', EN='ENX', D='X', M='XM', Q='xq', QM='xmq')
    c.sub(ir, CLK='CLKY', EN='ENY', D=y, M='YM', Q='yq', QM='ymq')
    c.sub(round_register(p), CLKX='CLKX', ENX='ENX', CLKY='CLKY', ENY='ENY', RND='RND', Q='rndq')
    c.sub(multiplier_array(p), X='xq', XM='xmq', Y='yq', YM='ymq', RND='rndq', FA='FA',
          MSP='msp', LSP='lsp')
    pr = product_register(p)
    c.sub(pr, CLK='CLKM', EN='ENM', FT='FT', D='msp', Q='msp_q')
    c.sub(pr, CLK='CLKL', EN='ENL', FT='FT', D='lsp', Q='lsp_q')
    c.sub(output_mux(p), MSP='msp_q', LSP='lsp_q', MSPSEL='MSPSEL', OEP_n='OEP_n', OEL_n='OEL_n',
          P='P', P_oe='P_oe', Y_out='Y_out', Y_oe='Y_oe')
    return c


def top(p, part):
    t = p.circuit('am29' + part, 'Am29' + part)
    for n, w in PINS_IN[part]:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    if part == '516':
        k = dict(CLKX='CLKX', CLKY='CLKY', CLKM='CLKM', CLKL='CLKL', ENX=t.const(1),
                 ENY=t.const(1), ENM=t.const(1), ENL=t.const(1))
    else:
        enp = t.NOT('ENP_n')
        k = dict(CLKX='CLK', CLKY='CLK', CLKM='CLK', CLKL='CLK', ENX=t.NOT('ENX_n'),
                 ENY=t.NOT('ENY_n'), ENM=enp, ENL=enp)
    t.sub(core(p), **k, **{n: n for n, _ in COMMON_IN + PINS_OUT})
    return t


def build(part='516'):
    p = circ.Project('am29' + part)
    top(p, part)
    return p


def vectors(cycles=3000, seed=1, part='516'):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, part)
    m = model.Am29516(part)
    v = circ.Vectors(PINS_IN[part] + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS[part], (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        if part == '516':
            pins = {k: s[k] for k, _ in COMMON_IN}
            v.row(dict(pins, CLKX=0, CLKY=0, CLKM=0, CLKL=0, **out))
            v.row(dict(pins, CLKX=s['CX'], CLKY=s['CY'], CLKM=s['CM'], CLKL=s['CL']))
        else:
            v.row(dict(s, CLK=0, **out))
            v.row(dict(s, CLK=1))
    return v


def run(part, here):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(here, '..')
    return circ.main(lambda: build(part), os.path.join(root, 'logisim', 'am29%s.circ' % part),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(cycles, seed, part))


if __name__ == '__main__':
    sys.exit(run('516', HERE))
