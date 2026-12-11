#!/usr/bin/env python3
"""Logisim Evolution circuits for the Am2956, Am2957 and their _CLK parts: the
latch (or register) and the three-state output as subcircuits. The test runs
the family model's random stimulus. Latch parts take three rows per line: a
closing G is lowered first, then D applied with the outputs don't-care, then
an opening G raised and the outputs checked. _CLK parts take two (outputs,
then the CLK edge).

Usage: LOGISIM_JAR=... am2956_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2956_model as model  # noqa: E402


def pins(clocked):
    return ([('CLK', 1)] if clocked else []) + [('G', 1), ('OE_n', 1), ('D', 8)], [('Y', 8), ('Y_oe', 1)]


def build(part='2956', clocked=False):
    name = 'am%s%s' % (part, '_clk' if clocked else '')
    p = circ.Project(name)
    t = p.circuit(name, 'Am%s%s' % (part, '_CLK' if clocked else ''))
    ins, outs = pins(clocked)
    for n, w in ins:
        t.input(n, w)
    for n, w in outs:
        t.output(n, w)
    if clocked:
        r = p.circuit('am2956_clk_register', 'register: loads D at CLK while G is HIGH')
        r.input('CLK'), r.input('G'), r.input('D', 8), r.output('Q', 8)
        r.add('Register', [('width', 8)], label='Q', q='Q', d='D', clk='CLK', en='G')
        t.sub(r, CLK='CLK', G='G', D='D', Q='q')
    else:
        r = p.circuit('am2956_latch', 'latches: transparent while G is HIGH')
        r.input('G'), r.input('D', 8), r.output('Q', 8)
        r.add('Register', [('width', 8), ('trigger', 'high')], label='Q', q='Q', d='D', clk='G')
        t.sub(r, G='G', D='D', Q='q')
    o = p.circuit('am2956_output', 'three-state output' + (' (inverting)' if part == '2957' else ''))
    o.input('OE_n'), o.input('Q', 8), o.output('Y', 8), o.output('Y_oe')
    if part == '2957':
        o.NOT('Q', out='Y', width=8)
    else:
        o.add('Buffer', [('width', 8)], out='Y', **{'in': 'Q'})
    o.NOT('OE_n', out='Y_oe')
    t.sub(o, OE_n='OE_n', Q='q', Y='Y', Y_oe='Y_oe')
    return p


def vectors(lines=3000, seed=1, part='2956', clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    m = model.Am2956(part, clocked)
    ins, outs = pins(clocked)
    v = circ.Vectors(ins + outs, seq=True)
    prev = dict(G=0, OE_n=1, D=0)
    if not clocked:
        v.row(dict(prev, G=1))
        v.row(prev)                                   # latches start at 0, as the model
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        if clocked:
            v.row(dict(s, CLK=0, **out))
            v.row(dict(s, CLK=1))
            continue
        g = prev['G'] & s['G']
        v.row(dict(prev, G=g))
        v.row(dict(s, G=g))
        v.row(dict(s, **out))
        prev = s
    return v


def run(part='2956', clocked=False, root=None):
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
