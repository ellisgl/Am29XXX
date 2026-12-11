#!/usr/bin/env python3
"""Logisim Evolution circuits for the Am2950, Am2951, Am2952, Am2953 and the
Am2950_CLK and Am2951_CLK: the R and S registers, the FR and FS flags and the
two bus outputs as subcircuits. The test runs the family model's random
stimulus. Base parts take three rows per line (outputs checked with the
clocks LOW, then CPR/CPS raised, then CLRR/CLRS raised, as the testbench
does); _CLK parts take two (outputs, then the CLK edge).

Usage: LOGISIM_JAR=... am2950_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2950_model as model  # noqa: E402


def pins(part, clocked):
    flags = part in ('2950', '2951')
    ins = [('CLK', 1)] if clocked else [('CPR', 1), ('CPS', 1)]
    ins += [('CER_n', 1), ('CES_n', 1)]
    if flags:
        ins += [('CLRR', 1), ('CLRS', 1)]
    ins += [('OEBR_n', 1), ('OEAS_n', 1), ('A_in', 8), ('B_in', 8)]
    outs = [('A_out', 8), ('A_oe', 1), ('B_out', 8), ('B_oe', 1)]
    if flags:
        outs += [('FR', 1), ('FS', 1)]
    return ins, outs


def register(p):
    c = p.circuit('am2950_register', 'R or S register')
    c.input('CP'), c.input('CE_n'), c.input('D', 8), c.output('Q', 8)
    c.add('Register', [('width', 8)], label='Q', q='Q', d='D', clk='CP', en=c.NOT('CE_n'))
    return c


def flag(p):
    c = p.circuit('am2950_flag', 'flag: set on CP, cleared on CLR')
    c.input('CP'), c.input('CE_n'), c.input('CLR'), c.output('F')
    c.add('Register', [('width', 1)], label='s', q='s', d=c.NOT('c'), clk='CP', en=c.NOT('CE_n'))
    c.add('Register', [('width', 1)], label='c', q='c', d='s', clk='CLR')
    c.XOR('s', 'c', out='F')
    return c


def clk_flag(p):
    c = p.circuit('am2950_clk_flag', 'flag: set, or cleared on a new CLR, at CLK')
    c.input('CLK'), c.input('CE_n'), c.input('CLR'), c.output('F')
    c.add('Register', [('width', 1)], label='clr_d', q='clr_d', d='CLR', clk='CLK')
    clear = c.AND('CLR', c.NOT('clr_d'))
    c.add('Register', [('width', 1)], label='F', q='F', d=c.NOT(clear), clk='CLK',
          en=c.OR(clear, c.NOT('CE_n')))
    return c


def output(p, inv):
    c = p.circuit('am2950_output', 'three-state bus output' + (' (inverting)' if inv else ''))
    c.input('OE_n'), c.input('Q', 8), c.input('BUS_in', 8)
    c.output('Y', 8), c.output('Y_oe'), c.output('BUS', 8)
    if inv:
        c.NOT('Q', out='Y', width=8)
    else:
        c.add('Buffer', [('width', 8)], out='Y', **{'in': 'Q'})
    c.NOT('OE_n', out='Y_oe')
    c.mux('Y_oe', ['BUS_in', 'Y'], out='BUS', width=8)
    return c


def build(part='2950', clocked=False):
    name = 'am%s%s' % (part, '_clk' if clocked else '')
    p = circ.Project(name)
    t = p.circuit(name, 'Am%s%s' % (part, '_CLK' if clocked else ''))
    ins, outs = pins(part, clocked)
    for n, w in ins:
        t.input(n, w)
    for n, w in outs:
        t.output(n, w)
    cpr, cps = ('CLK', 'CLK') if clocked else ('CPR', 'CPS')
    reg = register(p)
    t.sub(reg, CP=cpr, CE_n='CER_n', D='a', Q='r')
    t.sub(reg, CP=cps, CE_n='CES_n', D='b', Q='s')
    o = output(p, part in ('2951', '2953'))
    t.sub(o, OE_n='OEBR_n', Q='r', BUS_in='B_in', Y='B_out', Y_oe='B_oe', BUS='b')
    t.sub(o, OE_n='OEAS_n', Q='s', BUS_in='A_in', Y='A_out', Y_oe='A_oe', BUS='a')
    if part in ('2950', '2951'):
        if clocked:
            f = clk_flag(p)
            t.sub(f, CLK='CLK', CE_n='CER_n', CLR='CLRR', F='FR')
            t.sub(f, CLK='CLK', CE_n='CES_n', CLR='CLRS', F='FS')
        else:
            f = flag(p)
            t.sub(f, CP='CPR', CE_n='CER_n', CLR='CLRR', F='FR')
            t.sub(f, CP='CPS', CE_n='CES_n', CLR='CLRS', F='FS')
    return p


def vectors(lines=3000, seed=1, part='2950', clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    m = model.Am2950(part, clocked)
    ins, outs = pins(part, clocked)
    v = circ.Vectors(ins + outs, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.TRACE, m.step(s)))
        out = {k: out[k] for k in model.OUTS}
        if clocked:
            v.row(dict(s, CLK=0, **out))
            v.row(dict(s, CLK=1))
            continue
        low = dict(s, CPR=0, CPS=0, CLRR=0, CLRS=0)
        v.row(dict(low, **out))
        v.row(dict(low, CPR=s['CPR'], CPS=s['CPS']))
        v.row(s)
    return v


def run(part='2950', clocked=False, root=None):
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    name = 'am%s%s' % (part, '_clk' if clocked else '')
    root = root or os.path.join(HERE, '..')
    return circ.main(lambda: build(part, clocked), os.path.join(root, 'logisim', name + '.circ'),
                     os.path.join(root, 'build', 'logisim_vectors.txt'),
                     vectors=lambda: vectors(lines, seed, part, clocked))


if __name__ == '__main__':
    sys.exit(run())
