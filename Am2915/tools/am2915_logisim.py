#!/usr/bin/env python3
"""Logisim Evolution circuits for the Am2915A, Am2916A and Am2917A three-state
bus transceivers and their _CLK parts: the Am2905 family's subcircuits
(../../Am2905/tools/am2905_logisim.py) with a three-state bus driver
(am2915_bus_driver). The test runs the family stimulus against
tools/am2915_model.py, with the Am2905 family's row order.

Usage: LOGISIM_JAR=... am2915_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2905', 'tools'))
sys.path.insert(0, HERE)
import am2905_logisim as base  # noqa: E402
import am2915_model as model  # noqa: E402
circ = base.circ
OC = {'2915': '2905', '2916': '2906', '2917': '2907'}


def pins(part):
    ins, outs = base.pins(OC[part])
    return ins, [('BUS_out', 4), ('BUS_oe', 1)] + outs[1:]


def bus_driver(p):
    c = p.circuit('am2915_bus_driver', 'three-state bus driver')
    c.input('BE_n'), c.input('D', 4), c.input('BUS_in', 4)
    c.output('BUS_out', 4), c.output('BUS_oe'), c.output('BUS', 4)
    c.NOT('D', out='BUS_out', width=4)
    c.NOT('BE_n', out='BUS_oe')
    c.mux('BUS_oe', ['BUS_in', 'BUS_out'], out='BUS', width=4)
    return c


def build(part='2915', clocked=False):
    oc = OC[part]
    name = 'am%s%s' % (part, '_clk' if clocked else '')
    p = circ.Project(name)
    t = p.circuit(name, 'Am%s%s' % (part, '_CLK' if clocked else ''))
    ins, outs = pins(part)
    for n, w in ins:
        t.input(n, w)
    for n, w in outs:
        t.output(n, w)
    if oc == '2907':
        t.sub(base.driver_register(p, oc), DRCP='DRCP', A='A', D='d')
        sel = 'A'
    else:
        t.sub(base.driver_register(p, oc), DRCP='DRCP', S='S', A='A', B='B', I='i', D='d')
        sel = 'i'
    t.sub(bus_driver(p), BE_n='BE_n', D='d', BUS_in='BUS_in', BUS_out='BUS_out', BUS_oe='BUS_oe',
          BUS='bus')
    kw = {'DRCP': 'DRCP'} if clocked else {}
    t.sub(base.receiver(p, clocked), RLE_n='RLE_n', BUS='bus', Q='q', **kw)
    if oc == '2906':
        t.NOT('q', out='R', width=4)
    else:
        t.sub(base.receiver_output(p), OE_n='OE_n', Q='q', R='R', R_oe='R_oe')
    if oc != '2905':
        t.sub(base.parity(p), BE_n='BE_n', I=sel, Q='q', ODD='ODD')
    return p


def vectors(lines=3000, seed=1, part='2915', clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.oc.gen(lines, seed)
    m = model.Am2915(part, clocked)
    ins, outs = pins(part)
    v = circ.Vectors(ins + outs, seq=True)
    zero = dict.fromkeys([n for n, _ in ins], 0)
    v.row(dict(zero, BE_n=1))                 # latches open on an undriven, LOW bus
    v.row(dict(zero, BE_n=1, RLE_n=1))        # then closed, holding 0 as the model
    prev = model.oc.pins()
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        if clocked:
            v.row(dict(s, DRCP=0, **out))
            v.row(dict(s, DRCP=1))
            continue
        rle = prev['RLE_n'] | s['RLE_n']
        v.row(dict(prev, RLE_n=rle))
        v.row(dict(s, RLE_n=rle, DRCP=prev['DRCP']))
        v.row(dict(s, DRCP=prev['DRCP']))
        v.row(dict(s, **out))
        prev = s
    return v


def run(part='2915', clocked=False, root=None):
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
