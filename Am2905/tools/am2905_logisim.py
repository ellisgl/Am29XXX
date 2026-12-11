#!/usr/bin/env python3
"""Logisim Evolution circuits for the Am2905, Am2906 and Am2907 bus
transceivers and their _CLK parts (logisim/<part>.circ in each folder).

One subcircuit per RTL module: the driver register (with the A/B mux on the
Am2905 and Am2906), the open-collector bus driver (the lines pulled LOW, and
the bus as the receiver sees it), the receiver latches (high-trigger
registers; edge-triggered on DRCP in the _CLK parts), the receiver output and
the Am2906/Am2907 parity. The test runs the family model's random stimulus
(tools/am2905_model.py gen): four rows per line in the testbench's order for
the latch parts, two (outputs, then the DRCP edge) for the clocked ones.

Usage: LOGISIM_JAR=... am2905_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2905_model as model  # noqa: E402


def pins(part):
    ins = [('DRCP', 1)] + ([('S', 1)] if part != '2907' else []) + [('A', 4)]
    ins += [('B', 4)] if part != '2907' else []
    ins += [('BE_n', 1), ('RLE_n', 1)] + ([('OE_n', 1)] if part != '2906' else [])
    ins += [('BUS_in', 4)]
    outs = [('BUS_low', 4), ('R', 4)] + ([('R_oe', 1)] if part != '2906' else [])
    outs += [('ODD', 1)] if part != '2905' else []
    return ins, outs


def driver_register(p, part):
    if part == '2907':
        c = p.circuit('am2907_driver_register', 'driver register')
        c.input('DRCP'), c.input('A', 4), c.output('D', 4)
        c.add('Register', [('width', 4)], label='D', q='D', d='A', clk='DRCP')
        return c
    c = p.circuit('am2905_driver_register', 'driver register')
    c.input('DRCP'), c.input('S'), c.input('A', 4), c.input('B', 4)
    c.output('I', 4), c.output('D', 4)
    c.mux('S', ['A', 'B'], out='I', width=4)
    c.add('Register', [('width', 4)], label='D', q='D', d='I', clk='DRCP')
    return c


def bus_driver(p):
    c = p.circuit('am2905_bus_driver', 'open-collector bus driver')
    c.input('BE_n'), c.input('D', 4), c.input('BUS_in', 4)
    c.output('BUS_low', 4), c.output('BUS', 4)
    c.mux('BE_n', ['D', c.const(0, 4)], out='BUS_low', width=4)
    c.AND('BUS_in', c.NOT('BUS_low', width=4), out='BUS', width=4)
    return c


def receiver(p, clocked):
    if clocked:
        c = p.circuit('am2905_clk_receiver_register', 'receiver register')
        c.input('DRCP'), c.input('RLE_n'), c.input('BUS', 4), c.output('Q', 4)
        c.add('Register', [('width', 4)], label='Q', q='Q', d='BUS', clk='DRCP',
              en=c.NOT('RLE_n'))
        return c
    c = p.circuit('am2905_receiver_latch', 'receiver latches')
    c.input('RLE_n'), c.input('BUS', 4), c.output('Q', 4)
    c.add('Register', [('width', 4), ('trigger', 'high')], label='Q', q='Q', d='BUS',
          clk=c.NOT('RLE_n'))
    return c


def receiver_output(p):
    c = p.circuit('am2905_receiver_output', 'receiver output')
    c.input('OE_n'), c.input('Q', 4), c.output('R', 4), c.output('R_oe')
    c.NOT('Q', out='R', width=4)
    c.NOT('OE_n', out='R_oe')
    return c


def parity(p):
    c = p.circuit('am2906_parity', 'odd parity')
    c.input('BE_n'), c.input('I', 4), c.input('Q', 4), c.output('ODD')
    c.mux('BE_n', [c.XNOR(*c.split('I', 4)), c.XNOR(*c.split('Q', 4))], out='ODD')
    return c


def build(part='2905', clocked=False):
    name = 'am%s%s' % (part, '_clk' if clocked else '')
    p = circ.Project(name)
    t = p.circuit(name, 'Am%s%s' % (part, '_CLK' if clocked else ''))
    ins, outs = pins(part)
    for n, w in ins:
        t.input(n, w)
    for n, w in outs:
        t.output(n, w)
    if part == '2907':
        t.sub(driver_register(p, part), DRCP='DRCP', A='A', D='d')
        sel = 'A'
    else:
        t.sub(driver_register(p, part), DRCP='DRCP', S='S', A='A', B='B', I='i', D='d')
        sel = 'i'
    t.sub(bus_driver(p), BE_n='BE_n', D='d', BUS_in='BUS_in', BUS_low='BUS_low', BUS='bus')
    kw = {'DRCP': 'DRCP'} if clocked else {}
    t.sub(receiver(p, clocked), RLE_n='RLE_n', BUS='bus', Q='q', **kw)
    if part == '2906':
        t.NOT('q', out='R', width=4)
    else:
        t.sub(receiver_output(p), OE_n='OE_n', Q='q', R='R', R_oe='R_oe')
    if part != '2905':
        t.sub(parity(p), BE_n='BE_n', I=sel, Q='q', ODD='ODD')
    return p


def vectors(lines=3000, seed=1, part='2905', clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    m = model.Am2905(part, clocked)
    ins, outs = pins(part)
    v = circ.Vectors(ins + outs, seq=True)
    zero = dict.fromkeys([n for n, _ in ins], 0)
    v.row(dict(zero, BE_n=1))                 # latches open on an undriven, LOW bus
    v.row(dict(zero, BE_n=1, RLE_n=1))        # then closed, holding 0 as the model
    prev = model.pins()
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


def run(part='2905', clocked=False, root=None):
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
