#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29334, block level (logisim/am29334.circ).

One subcircuit per RTL module (rtl/am29334_<unit>.v). Logisim's RAM has one
write port, so the 64 x 18 two-port RAM is built from 64 instances of a word
subcircuit (am29334_word): two 9-bit byte latches (registers with a
high-level trigger), each written from port B or else port A, selected by
comparing the port addresses with the word's index. The output latches are
also level-triggered registers.

The chip has no clock. Each model line (tools/am29334_model.py gen) becomes
three vector rows, in the order the datasheet's timing asks for: byte write
enables off, then the new addresses and data, then the whole line (outputs
checked). ../../Am29334_CLK/tools/am29334_clk_logisim.py reuses these blocks.

Usage: LOGISIM_JAR=... am29334_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29334_model as model  # noqa: E402

PINS_IN = [('ARA', 6), ('AWA', 6), ('ARB', 6), ('AWB', 6), ('DA', 18), ('DB', 18),
           ('WEAC_n', 1), ('WEAL_n', 1), ('WEAH_n', 1), ('WEBC_n', 1), ('WEBL_n', 1),
           ('WEBH_n', 1), ('LEA', 1), ('LEB', 1), ('OEA_n', 1), ('OEB_n', 1)]
PINS_OUT = [('YA', 18), ('YA_oe', 1), ('YB', 18), ('YB_oe', 1)]


def write_enable(p):
    c = p.circuit('am29334_write_enable', 'write_enable')
    c.input('WEC_n'), c.input('WEL_n'), c.input('WEH_n'), c.output('BE', 2)
    c.join([c.NOR('WEC_n', 'WEL_n'), c.NOR('WEC_n', 'WEH_n')], [1, 1], out='BE')
    return c


def address_mux(p):
    c = p.circuit('am29334_address_mux', 'address_mux')
    c.input('WEC_n'), c.input('AR', 6), c.input('AW', 6), c.output('ADDR', 6)
    c.mux('WEC_n', ['AW', 'AR'], out='ADDR', width=6)
    return c


def word(p, clocked):
    """One RAM word. Latched: Q is the word. Clocked: Q is the word's value
    after the next CLK edge (the clocked RAM reads through its writes)."""
    name = 'am29334_clk_word' if clocked else 'am29334_word'
    c = p.circuit(name, 'word')
    if clocked:
        c.input('CLK')
    c.input('IDX', 6), c.input('ADDR_A', 6), c.input('ADDR_B', 6)
    c.input('BE_A', 2), c.input('BE_B', 2), c.input('DA', 18), c.input('DB', 18)
    c.output('Q', 18)
    for port in 'AB':
        c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='ADDR_' + port, b='IDX',
              eq='SEL_' + port)
    bea, beb = c.split('BE_A', 2), c.split('BE_B', 2)
    da, db = c.bits('DA', 18, [(0, 8), (9, 17)]), c.bits('DB', 18, [(0, 8), (9, 17)])
    outs = []
    for k, nm in enumerate(('LO', 'HI')):
        wa = c.AND('SEL_A', bea[k], out='WA_' + nm)
        wb = c.AND('SEL_B', beb[k], out='WB_' + nm)
        we = c.OR(wa, wb, out='WE_' + nm)
        d = c.mux(wb, [da[k], db[k]], out='D_' + nm, width=9)      # B wins
        q = 'M_' + nm
        if clocked:
            c.add('Register', [('width', 9)], label=nm, q=q, d=d, clk='CLK', en=we)
            outs.append(c.mux(we, [q, d], width=9))
        else:
            c.add('Register', [('width', 9), ('trigger', 'high')], label=nm, q=q, d=d, clk=we)
            outs.append(q)
    c.join(outs, [9, 9], out='Q')
    return c


def ram(p, clocked):
    name = 'am29334_clk_ram' if clocked else 'am29334_ram'
    c = p.circuit(name, 'ram 64 x 18')
    if clocked:
        c.input('CLK')
    c.input('ADDR_A', 6), c.input('ADDR_B', 6), c.input('BE_A', 2), c.input('BE_B', 2)
    c.input('DA', 18), c.input('DB', 18)
    c.output('QA', 18), c.output('QB', 18)
    w = word(p, clocked)
    words = []
    for k in range(64):
        conn = dict(IDX=c.const(k, 6), ADDR_A='ADDR_A', ADDR_B='ADDR_B', BE_A='BE_A',
                    BE_B='BE_B', DA='DA', DB='DB', Q='w%d' % k)
        if clocked:
            conn['CLK'] = 'CLK'
        c.sub(w, **conn)
        words.append('w%d' % k)
    c.mux('ADDR_A', words, out='QA', width=18)
    c.mux('ADDR_B', words, out='QB', width=18)
    return c


def latch(p):
    c = p.circuit('am29334_latch', 'latch')
    c.input('LE'), c.input('D', 18), c.output('Q', 18)
    c.add('Register', [('width', 18), ('trigger', 'high')], label='Y', q='Q', d='D', clk='LE')
    return c


def clk_register(p):
    c = p.circuit('am29334_clk_register', 'register')
    c.input('CLK'), c.input('LE'), c.input('D', 18), c.output('Q', 18)
    c.add('Register', [('width', 18)], label='Y', q='Q', d='D', clk='CLK', en='LE')
    return c


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    if clocked:
        t.input('CLK')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    we, am = write_enable(p), address_mux(p)
    for x in 'AB':
        t.sub(we, WEC_n='WE%sC_n' % x, WEL_n='WE%sL_n' % x, WEH_n='WE%sH_n' % x,
              BE='be_' + x.lower())
        t.sub(am, WEC_n='WE%sC_n' % x, AR='AR' + x, AW='AW' + x, ADDR='addr_' + x.lower())
    conn = dict(ADDR_A='addr_a', ADDR_B='addr_b', BE_A='be_a', BE_B='be_b', DA='DA', DB='DB',
                QA='qa', QB='qb')
    if clocked:
        conn['CLK'] = 'CLK'
    t.sub(ram(p, clocked), **conn)
    if clocked:
        reg = clk_register(p)
        t.sub(reg, CLK='CLK', LE='LEA', D='qa', Q='YA')
        t.sub(reg, CLK='CLK', LE='LEB', D='qb', Q='YB')
    else:
        la = latch(p)
        t.sub(la, LE='LEA', D='qa', Q='YA')
        t.sub(la, LE='LEB', D='qb', Q='YB')
    t.NOT('OEA_n', out='YA_oe')
    t.NOT('OEB_n', out='YB_oe')
    return t


def build():
    p = circ.Project('am29334')
    top(p, 'am29334', 'Am29334', False)
    return p


def stimulus(lines, seed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed)
    for line in buf.getvalue().split('\n')[:-1]:
        yield dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))


def vectors(lines=3000, seed=1):
    m = model.Am29334()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = {n: (1 if n.endswith('_n') else 0) for n, _ in PINS_IN}
    for s in stimulus(lines, seed):
        o = m.step(s)
        off = dict(prev, WEAL_n=1, WEAH_n=1, WEBL_n=1, WEBH_n=1, LEA=0, LEB=0)
        v.row(off)                                         # byte writes end
        v.row(dict(s, WEAL_n=1, WEAH_n=1, WEBL_n=1, WEBH_n=1, LEA=0, LEB=0))  # new address
        v.row(dict(s, YA=o['YA'], YA_oe=o['YA_oe'], YB=o['YB'], YB_oe=o['YB_oe']))
        prev = s
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29334.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
