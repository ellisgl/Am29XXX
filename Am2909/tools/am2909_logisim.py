#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2909, gate level (logisim/am2909.circ).

One subcircuit per RTL module (rtl/am2909_<unit>.v), built from registers,
multiplexers, adders and gates; pins are the RTL's ports. The test runs
random microinstructions against the reference model (tools/am2909_model.py)
in Logisim, two vector rows per clock cycle. The Am2911 generator
(../../Am2911/tools/am2911_logisim.py) reuses these subcircuits.

Usage: LOGISIM_JAR=... am2909_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2909_model as model  # noqa: E402


def address_reg(p):
    c = p.circuit('am2909_address_reg', 'address_reg')
    c.input('CP'), c.input('RE_n'), c.input('R', 4), c.output('Q', 4)
    c.add('Register', [('width', 4)], label='AR', q='Q', d='R', clk='CP', en=c.NOT('RE_n'))
    return c


def stack_pointer(p):
    c = p.circuit('am2909_stack_pointer', 'stack_pointer')
    c.input('CP'), c.input('FE_n'), c.input('PUP')
    c.output('SP', 2), c.output('SP_UP', 2)
    c.add('Adder', [('width', 2)], a='SP', b=c.const(1, 2), out='SP_UP')
    dn = c.tmp('dn')
    c.add('Adder', [('width', 2)], a='SP', b=c.const(3, 2), out=dn)     # SP - 1
    nxt = c.mux('PUP', [dn, 'SP_UP'], width=2)
    c.add('Register', [('width', 2)], label='SP', q='SP', d=nxt, clk='CP', en=c.NOT('FE_n'))
    return c


def file_(p):
    """4 x 4 stack file: four registers, a write decoder, a read multiplexer."""
    c = p.circuit('am2909_file', 'file 4 x 4')
    c.input('CP'), c.input('WE'), c.input('WADDR', 2), c.input('DIN', 4), c.input('RADDR', 2)
    c.output('DOUT', 4)
    c.add('Decoder', [('select', 2)], sel='WADDR', **{'out%d' % k: 'ws%d' % k for k in range(4)})
    words = []
    for k in range(4):
        words.append('m%d' % k)
        c.add('Register', [('width', 4)], label='M%d' % k, q='m%d' % k, d='DIN', clk='CP',
              en=c.AND('WE', 'ws%d' % k))
    c.mux('RADDR', words, out='DOUT', width=4)
    return c


def mux(p):
    c = p.circuit('am2909_mux', 'mux')
    c.input('S', 2)
    for n in ('UPC', 'AR', 'STK0', 'D'):
        c.input(n, 4)
    c.output('X', 4)
    c.mux('S', ['UPC', 'AR', 'STK0', 'D'], out='X', width=4)
    return c


def output(p):
    c = p.circuit('am2909_output', 'output')
    c.input('X', 4), c.input('ORI', 4), c.input('ZERO_n'), c.input('OE_n')
    c.output('Y', 4), c.output('Y_oe')
    c.AND(c.OR('X', 'ORI', width=4), c.join(['ZERO_n'] * 4, [1] * 4), out='Y', width=4)
    c.NOT('OE_n', out='Y_oe')
    return c


def incrementer(p):
    c = p.circuit('am2909_incrementer', 'incrementer')
    c.input('Y', 4), c.input('CN'), c.output('INC', 4), c.output('CN4')
    c.add('Adder', [('width', 4)], a='Y', b=c.const(0, 4), cin='CN', out='INC', cout='CN4')
    return c


def upc(p):
    c = p.circuit('am2909_upc', 'upc')
    c.input('CP'), c.input('D', 4), c.output('Q', 4)
    c.add('Register', [('width', 4)], label='uPC', q='Q', d='D', clk='CP')
    return c


def core(p, top):
    """Instantiate the Am2909 blocks in circuit top, on its nets."""
    subs = dict(ar=address_reg(p), sp=stack_pointer(p), file=file_(p), mux=mux(p),
                out=output(p), inc=incrementer(p), upc=upc(p))
    top.sub(subs['ar'], CP='CP', RE_n='RE_n', R='R', Q='ar')
    top.sub(subs['sp'], CP='CP', FE_n='FE_n', PUP='PUP', SP='sp', SP_UP='sp_up')
    top.sub(subs['file'], CP='CP', WE=top.expr('~FE_n & PUP'), WADDR='sp_up', DIN='upc',
            RADDR='sp', DOUT='stk0')
    top.sub(subs['mux'], S='S', UPC='upc', AR='ar', STK0='stk0', D='D', X='x')
    top.sub(subs['out'], X='x', ORI='ORI', ZERO_n='ZERO_n', OE_n='OE_n', Y='Y', Y_oe='Y_oe')
    top.sub(subs['inc'], Y='Y', CN='CN', INC='inc', CN4='CN4')
    top.sub(subs['upc'], CP='CP', D='inc', Q='upc')


PINS_IN = [('CP', 1), ('S', 2), ('FE_n', 1), ('PUP', 1), ('RE_n', 1), ('R', 4), ('D', 4),
           ('ORI', 4), ('ZERO_n', 1), ('OE_n', 1), ('CN', 1)]
PINS_OUT = [('Y', 4), ('Y_oe', 1), ('CN4', 1)]


def build():
    p = circ.Project('am2909')
    top = p.circuit('am2909', 'Am2909')
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    core(p, top)
    return p


def vectors(cycles=3000, seed=1, am2911=False):
    """Random cycles as in am2909_model.gen; for the Am2911, R = D, ORI = 0."""
    rng = random.Random(seed)
    sq = model.Seq(4)
    ins_cols = [c for c in PINS_IN if not (am2911 and c[0] in ('R', 'ORI'))]
    v = circ.Vectors(ins_cols + PINS_OUT, seq=True)
    for _ in range(cycles):
        d = rng.randrange(16)
        r = d if am2911 else rng.randrange(16)
        ori = 0 if am2911 else (rng.randrange(16) if rng.random() < 0.2 else 0)
        s, fe_n, pup, re_n = (rng.randrange(4), int(rng.random() < 0.4), rng.randrange(2),
                              int(rng.random() < 0.6))
        zero_n, oe_n, cn = (int(rng.random() < 0.93), int(rng.random() < 0.15),
                            int(rng.random() < 0.85))
        o = sq.cycle(s, fe_n, pup, re_n, r, d, ori, zero_n, oe_n, cn)
        ins = dict(S=s, FE_n=fe_n, PUP=pup, RE_n=re_n, D=d, ZERO_n=zero_n, OE_n=oe_n, CN=cn)
        if not am2911:
            ins.update(R=r, ORI=ori)
        v.row(dict(ins, CP=0, Y=o['Y'], Y_oe=o['Y_oe'], CN4=o['CN4']))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2909.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
