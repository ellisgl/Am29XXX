#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2904 (logisim/am2904.circ).

One subcircuit per RTL module (rtl/am2904_<unit>.v): the micro and machine
status registers, the condition code (CT) multiplexer, the shift linkage
multiplexer, the carry-in multiplexer and the Y output multiplexer.

Instruction decoding uses "select" ROMs: a ROM addressed by instruction bits
holds, for each output, the index of the candidate net a multiplexer passes.
The status register ROMs are built from the instruction groups of Tables 1
and 2; the shift linkage ROM is read from the case table in
rtl/am2904_shift_mux.v. The test runs the reference model's random stimulus
(tools/am2904_model.py gen) in Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am2904_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2904_model as model  # noqa: E402

CARRY_INV_U = (0o30, 0o31, 0o50, 0o51, 0o70, 0o71)
CARRY_INV_M = (0o10, 0o11) + CARRY_INV_U


def micro_sr(p):
    """uSR: per bit, a select ROM over I5-0 picks the next value."""
    c = p.circuit('am2904_micro_sr', 'micro SR')
    c.input('CP'), c.input('CEu_n'), c.input('I', 6), c.input('ST', 4), c.input('M', 4)
    c.output('U', 4)
    # candidates: 0 ST, 1 M, 2 one, 3 zero, 4 U (hold), 5 ~ST, 6 ST | U
    table = []
    for i in range(64):
        sel = [0, 0, 0, 0]
        if i in (0o00, 0o02):
            sel = [1] * 4
        elif i == 0o01:
            sel = [2] * 4
        elif i == 0o03:
            sel = [3] * 4
        elif 0o10 <= i <= 0o17:
            sel = [4] * 4
            sel[i >> 1 & 3] = 2 if i & 1 else 3
        elif i in (0o06, 0o07):
            sel[3] = 6
        elif i in CARRY_INV_U:
            sel[1] = 5
        table.append(sel[0] | sel[1] << 3 | sel[2] << 6 | sel[3] << 9)
    c.rom('I', 'SEL', 6, 12, table, label='DECODE')
    sels = c.bits('SEL', 12, [(3 * b, 3 * b + 2) for b in range(4)])
    st, m, u = c.split('ST', 4), c.split('M', 4), c.split('U', 4)
    d = []
    for b in range(4):
        cand = [st[b], m[b], c.const(1), c.const(0), u[b], c.NOT(st[b]), c.OR(st[b], u[b]),
                c.const(0)]
        d.append(c.mux(sels[b], cand, selw=3))
    c.add('Register', [('width', 4)], label='USR', q='U', d=c.join(d, [1] * 4), clk='CP',
          en=c.NOT('CEu_n'))
    return c


def machine_sr(p):
    """MSR: select ROM per bit, then the bit enables, then the shift MC load."""
    c = p.circuit('am2904_machine_sr', 'machine SR')
    c.input('CP'), c.input('CEM_n'), c.input('E_n', 4), c.input('I', 6), c.input('ST', 4)
    c.input('U', 4), c.input('Y', 4), c.input('SH_LOAD'), c.input('SH_MC')
    c.output('M', 4)
    # candidates: 0 ST, 1 Y, 2 one, 3 U, 4 zero, 5 ~M, 6 swap (C<->OVR), 7 ~ST
    table = []
    for i in range(64):
        sel = {0o00: [1] * 4, 0o01: [2] * 4, 0o02: [3] * 4, 0o03: [4] * 4,
               0o05: [5] * 4, 0o04: [0, 6, 0, 6]}.get(i, [0, 0, 0, 0])
        if i in CARRY_INV_M:
            sel = [0, 7, 0, 0]
        table.append(sel[0] | sel[1] << 3 | sel[2] << 6 | sel[3] << 9)
    c.rom('I', 'SEL', 6, 12, table, label='DECODE')
    sels = c.bits('SEL', 12, [(3 * b, 3 * b + 2) for b in range(4)])
    st, y, u, m = (c.split(n, 4) for n in ('ST', 'Y', 'U', 'M'))
    e = c.split('E_n', 4)
    swap = [m[0], m[3], m[2], m[1]]
    nx = []
    for b in range(4):
        cand = [st[b], y[b], c.const(1), u[b], c.const(0), c.NOT(m[b]), swap[b], c.NOT(st[b])]
        d = c.mux(sels[b], cand, selw=3)
        hold = c.OR('CEM_n', e[b])
        v = c.mux(hold, [d, m[b]])
        if b == 1:
            v = c.mux('SH_LOAD', [v, 'SH_MC'])
        nx.append(v)
    c.add('Register', [('width', 4)], label='MSR', q='M', d=c.join(nx, [1] * 4), clk='CP')
    return c


def cc_mux(p):
    c = p.circuit('am2904_cc_mux', 'CT mux')
    c.input('I', 6), c.input('U', 4), c.input('M', 4), c.input('ST', 4), c.output('CT')
    i = c.split('I', 6)
    i54 = c.join([i[4], i[5]], [1, 1])
    s = c.mux(i54, ['U', 'U', 'M', 'ST'], width=4)
    z, cy, n, v = c.split(s, 4)
    mn = c.bit('M', 4, 2)
    stn = c.bit('ST', 4, 2)
    nv = c.XOR(n, v)
    ncz = c.OR(c.NOT(cy), z)
    direct = c.AND(i[4], i[5])
    col0 = c.NOR(i[4], i[5])
    t4 = c.mux(direct, [c.OR(cy, z), ncz])
    t7 = c.mux(col0, [n, c.XOR(stn, mn)])
    i31 = c.join([i[1], i[2], i[3]], [1, 1, 1])
    t = c.mux(i31, [c.OR(nv, z), nv, z, v, t4, cy, ncz, t7], selw=3)
    c.XOR(t, i[0], out='CT')
    return c


def shift_table():
    """Table 6 from the RTL's case statements: per code, the candidate index
    of SIO0, SIOn, QIO0, QIOn and of the MC load (15 = no load)."""
    names = ['0', '1', 'MC', 'MN', 'IC', 'IN ^ IOVR', 'SIO0_in', 'SIOn_in', 'QIO0_in', 'QIOn_in']
    text = open(os.path.join(HERE, '..', 'rtl', 'am2904_shift_mux.v')).read()
    down, up = text.split('end else begin')
    table = [None] * 32
    for half, base in ((down, 0), (up, 16)):
        for m in re.finditer(r"(4'h([0-9A-F])|default): begin (.*?) end", half):
            k = int(m.group(2), 16) if m.group(2) else 15
            f = dict(re.findall(r'(\w+) = ([^;]+);', m.group(3)))
            sel = [names.index(f[o]) if o in f else 0
                   for o in ('SIO0_out', 'SIOn_out', 'QIO0_out', 'QIOn_out')]
            sel.append(names.index(f['MC_d']) if f.get('ld') == '1' else 15)
            table[base + k] = sum(s << 4 * j for j, s in enumerate(sel))
    assert None not in table
    return table


def shift_mux(p):
    c = p.circuit('am2904_shift_mux', 'shift linkage')
    for n in ('SE_n', 'MC', 'MN', 'IC', 'IN', 'IOVR', 'SIO0_in', 'SIOn_in', 'QIO0_in', 'QIOn_in'):
        c.input(n)
    c.input('I', 5)
    for n in ('SIO0', 'SIOn', 'QIO0', 'QIOn'):
        c.output(n + '_out'), c.output(n + '_oe')
    c.output('MC_load'), c.output('MC_d')
    c.rom('I', 'SEL', 5, 20, shift_table(), label='TABLE6')
    sels = c.bits('SEL', 20, [(4 * j, 4 * j + 3) for j in range(5)])
    cand = [c.const(0), c.const(1), 'MC', 'MN', 'IC', c.XOR('IN', 'IOVR'),
            'SIO0_in', 'SIOn_in', 'QIO0_in', 'QIOn_in'] + [c.const(0)] * 6
    for j, n in enumerate(('SIO0', 'SIOn', 'QIO0', 'QIOn')):
        c.mux(sels[j], cand, out=n + '_out', selw=4)
    c.mux(sels[4], cand, out='MC_d', selw=4)
    se = c.NOT('SE_n')
    up = c.bit('I', 5, 4)
    c.AND(se, up, out='SIO0_oe'), c.AND(se, up, out='QIO0_oe')
    dn = c.NOT(up)
    c.AND(se, dn, out='SIOn_oe'), c.AND(se, dn, out='QIOn_oe')
    load = c.NAND(*c.split(sels[4], 4))                 # index 15 = no load
    c.AND(load, se, out='MC_load')
    return c


def carry_mux(p):
    c = p.circuit('am2904_carry_mux', 'carry-in mux')
    c.input('SEL', 2), c.input('I5'), c.input('I3'), c.input('I2'), c.input('I1')
    c.input('CX'), c.input('UC'), c.input('MC'), c.output('C0')
    reg = c.mux('I5', ['UC', 'MC'])
    c.expr('reg ^ I3 & ~I2 & ~I1'.replace('reg', reg), out='zinv')
    c.mux('SEL', [c.const(0), c.const(1), 'CX', 'zinv'], out='C0')
    return c


def y_mux(p):
    c = p.circuit('am2904_y_mux', 'Y mux')
    c.input('I', 6), c.input('OEY_n'), c.input('U', 4), c.input('M', 4), c.input('ST', 4)
    c.output('Y', 4), c.output('Y_oe')
    i = c.split('I', 6)
    c.mux(c.join([i[4], i[5]], [1, 1]), ['U', 'U', 'M', 'ST'], out='Y', width=4)
    c.AND(c.NOT('OEY_n'), c.OR(*i), out='Y_oe')
    return c


PINS_IN = [('CP', 1), ('I', 13), ('CEu_n', 1), ('CEM_n', 1), ('EZ_n', 1), ('EC_n', 1),
           ('EN_n', 1), ('EOVR_n', 1), ('IZ', 1), ('IC', 1), ('IN', 1), ('IOVR', 1), ('CX', 1),
           ('OEY_n', 1), ('OECT_n', 1), ('SE_n', 1), ('Y_in', 4), ('SIO0_in', 1),
           ('SIOn_in', 1), ('QIO0_in', 1), ('QIOn_in', 1)]
PINS_OUT = [('Y_out', 4), ('Y_oe', 1), ('CT', 1), ('CT_OE', 1), ('C0', 1),
            ('SIO0_out', 1), ('SIO0_oe', 1), ('SIOn_out', 1), ('SIOn_oe', 1),
            ('QIO0_out', 1), ('QIO0_oe', 1), ('QIOn_out', 1), ('QIOn_oe', 1)]


def build():
    p = circ.Project('am2904')
    top = p.circuit('am2904', 'Am2904')
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in PINS_OUT:
        top.output(n, w)
    i = top.split('I', 13)
    i50 = top.join(i[0:6], [1] * 6)
    st = top.join(['IZ', 'IC', 'IN', 'IOVR'], [1] * 4)
    e = top.join(['EZ_n', 'EC_n', 'EN_n', 'EOVR_n'], [1] * 4)
    top.sub(micro_sr(p), CP='CP', CEu_n='CEu_n', I=i50, ST=st, M='m', U='u')
    top.sub(machine_sr(p), CP='CP', CEM_n='CEM_n', E_n=e, I=i50, ST=st, U='u', Y='Y_in',
            SH_LOAD='sh_load', SH_MC='sh_mc', M='m')
    top.sub(cc_mux(p), I=i50, U='u', M='m', ST=st, CT='CT')
    top.NOT('OECT_n', out='CT_OE')
    mbits = top.split('m', 4)
    top.sub(shift_mux(p), I=top.join(i[6:11], [1] * 5), SE_n='SE_n', MC=mbits[1], MN=mbits[2],
            IC='IC', IN='IN', IOVR='IOVR', SIO0_in='SIO0_in', SIOn_in='SIOn_in',
            QIO0_in='QIO0_in', QIOn_in='QIOn_in', SIO0_out='SIO0_out', SIO0_oe='SIO0_oe',
            SIOn_out='SIOn_out', SIOn_oe='SIOn_oe', QIO0_out='QIO0_out', QIO0_oe='QIO0_oe',
            QIOn_out='QIOn_out', QIOn_oe='QIOn_oe', MC_load='sh_load', MC_d='sh_mc')
    top.sub(carry_mux(p), SEL=top.join(i[11:13], [1, 1]), I5=i[5], I3=i[3], I2=i[2], I1=i[1],
            CX='CX', UC=top.bit('u', 4, 1), MC=mbits[1], C0='C0')
    top.sub(y_mux(p), I=i50, OEY_n='OEY_n', U='u', M='m', ST=st, Y='Y_out', Y_oe='Y_oe')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am2904()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        v.row(dict(s, CP=0, **out))
        v.row(dict(s, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2904.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
