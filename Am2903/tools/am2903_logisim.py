#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2903, block level
(logisim/am2903.circ).

One subcircuit per RTL module (rtl/am2903_<unit>.v). The instruction
decoding of the PLA, ALU, ALU shifter, flags and zero logic is done by small
ROMs: each ROM is addressed by the control inputs and holds, for one output,
the number of the input of a multiplexer that picks among the data signals
(F bits, shift inputs, parity, ...). The tables are written from the same
case statements as the RTL.

The test runs the reference model (tools/am2903_model.py) on its random
stimulus, two rows per clock cycle. The open-collector Z line is an input
pin carrying the settled line value from the model, as Z_out & Zext.

Usage: LOGISIM_JAR=... am2903_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2903_model as model  # noqa: E402


def select(c, label, ctrl, cands, outs, fn, width=1):
    """One ROM per output: ctrl is [(net, name, bits)] (low bits first),
    cands [(name, net)], outs the output nets; fn(dict of ctrl values) gives
    {out: candidate name}. Each output is a multiplexer over cands."""
    aw = sum(b for _, _, b in ctrl)
    names = [n for n, _ in cands]
    sw = max(1, (len(cands) - 1).bit_length())
    zero = c.const(0, width)
    nets = [n for _, n in cands] + [zero] * ((1 << sw) - len(cands))
    tables = {o: [] for o in outs}
    for a in range(1 << aw):
        vals, k = {}, 0
        for _, name, b in ctrl:
            vals[name] = (a >> k) & ((1 << b) - 1)
            k += b
        pick = fn(vals)
        for o in outs:
            tables[o].append(names.index(pick[o]))
    addr = c.join([n for n, _, _ in ctrl], [b for _, _, b in ctrl]) if len(ctrl) > 1 \
        else ctrl[0][0]
    for o in outs:
        s = c.rom(addr, c.tmp('sel'), aw, sw, tables[o], label='%s_%s' % (label, o))
        c.mux(s, nets, out=o, width=width, selw=sw)


# ------------------------------------------------------------------ PLA
def pla_fn(v):
    i = v['I']
    dst, special = i >> 5, (i & 0x1F) == 0
    sp_ok = special and (not dst & 1 or dst == 5)
    if special:
        qop = 1 if dst in (0, 2, 6) else 2 if dst in (8, 0xE, 0xA, 0xC) else 0
        write_n = not sp_ok
    else:
        qop = 1 if dst in (2, 3, 5) else 3 if dst in (6, 7) else 2 if dst in (0xA, 0xB, 0xD) \
            else 0
        write_n = dst in (5, 6, 0xC, 0xD)
    return dict(SPECIAL=int(special), SP_OK=int(sp_ok), QOP0=qop & 1, QOP1=qop >> 1,
                WRN=int(write_n))


def pla(p):
    c = p.circuit('am2903_pla', 'pla')
    c.input('I', 9), c.input('IEN_n'), c.input('LSS_n'), c.input('WRITE_MSS_in')
    c.output('DST', 4), c.output('SPECIAL'), c.output('SP_OK'), c.output('LSS'), c.output('MSS')
    c.output('QOP', 2), c.output('WRITE_MSS_out'), c.output('WRITE_MSS_oe')
    select(c, 'PLA', [('I', 'I', 9)], [('0', c.const(0)), ('1', c.const(1))],
           ['SPECIAL', 'SP_OK', 'QOP0', 'QOP1', 'WRN'],
           lambda v: {k: str(x) for k, x in pla_fn(v).items()})
    c.join(['QOP0', 'QOP1'], [1, 1], out='QOP')
    c.add('Buffer', [('width', 4)], out='DST', **{'in': c.bits('I', 9, [(5, 8)])[0]})
    c.NOT('LSS_n', out='LSS')
    c.expr('LSS_n & ~WRITE_MSS_in', out='MSS')
    c.OR('IEN_n', 'WRN', out='WRITE_MSS_out')
    c.NOT('LSS_n', out='WRITE_MSS_oe')
    return c


# ------------------------------------------------------------------ ALU
def alu_fn(v):
    fn, i0, sf, z, lss = v['FN'], v['I0'], v['SF'], v['Z'], v['LSS']
    ra, sa, gl, pl, logic, fl = 'Z0', 'S', 'Z0', 'ONES', '0', 'Z0'
    if fn == 0 and not i0:
        if sf in (0, 2):
            ra = 'R' if z else 'Z0'
        elif sf == 6:
            ra = 'NR' if z else 'Z0'
        elif sf == 4:
            ra = 'ONE' if lss else 'Z0'
        elif sf == 5:
            sa = 'NS' if z else 'S'
        elif sf in (0xC, 0xE):
            ra = 'NR' if z else 'R'
    else:
        logic = '1'
        if fn == 0:
            fl = 'ONES'
        elif fn == 1:
            ra, logic = 'NR', '0'
        elif fn == 2:
            ra, sa, logic = 'R', 'NS', '0'
        elif fn == 3:
            ra, logic = 'R', '0'
        elif fn == 4:
            logic = '0'
        elif fn == 5:
            sa, logic = 'NS', '0'
        elif fn == 6:
            ra, sa, logic = 'R', 'Z0', '0'
        elif fn == 7:
            ra, sa, logic = 'NR', 'Z0', '0'
        elif fn == 8:
            fl = 'Z0'
        elif fn == 9:
            fl = gl = 'NRS'
        elif fn == 0xA:
            fl, gl, pl = 'XNOR', 'AND', 'OR'
        elif fn == 0xB:
            fl, gl, pl = 'XOR', 'NRS', 'OR'
        elif fn == 0xC:
            fl = gl = 'AND'
        elif fn == 0xD:
            fl = gl = 'NOR'
        elif fn == 0xE:
            fl, gl = 'NAND', 'AND'
        else:
            fl, gl = 'OR', 'NOR'
    return dict(RA=ra, SA=sa, GL=gl, PL=pl, LOGIC=logic, FL=fl)


def alu(p):
    c = p.circuit('am2903_alu', 'alu')
    c.input('FN', 4), c.input('I0'), c.input('SF', 4), c.input('Z'), c.input('LSS')
    c.input('R', 4), c.input('S', 4), c.input('CN')
    for o in ('F', 4), ('G', 1), ('P', 1), ('C3', 1), ('C4', 1), ('LOGIC', 1):
        c.output(*o)
    w4 = {'Z0': c.const(0, 4), 'ONES': c.const(15, 4), 'ONE': c.const(1, 4), 'R': 'R', 'S': 'S',
          'NR': c.NOT('R', width=4), 'NS': c.NOT('S', width=4)}
    w4.update(AND=c.AND('R', 'S', width=4), OR=c.OR('R', 'S', width=4),
              XOR=c.XOR('R', 'S', width=4), XNOR=c.XNOR('R', 'S', width=4),
              NAND=c.NAND('R', 'S', width=4), NOR=c.NOR('R', 'S', width=4),
              NRS=c.AND(w4['NR'], 'S', width=4))
    ctrl = [('FN', 'FN', 4), ('I0', 'I0', 1), ('SF', 'SF', 4), ('Z', 'Z', 1), ('LSS', 'LSS', 1)]
    lists = {'RA': ['Z0', 'R', 'NR', 'ONE'], 'SA': ['S', 'NS', 'Z0'],
             'GL': ['Z0', 'NRS', 'AND', 'NOR'], 'PL': ['ONES', 'OR'],
             'FL': ['Z0', 'ONES', 'NRS', 'XNOR', 'XOR', 'AND', 'NOR', 'NAND', 'OR']}
    for o, names in lists.items():
        select(c, 'ALU', ctrl, [(n, w4[n]) for n in names], [o], alu_fn, width=4)
    select(c, 'ALU', ctrl, [('0', c.const(0)), ('1', c.const(1))], ['LOGIC'], alu_fn)
    gi = c.mux('LOGIC', [c.AND('RA', 'SA', width=4), 'GL'], width=4)
    pi = c.mux('LOGIC', [c.OR('RA', 'SA', width=4), 'PL'], width=4)
    g0, g1, g2, g3 = c.split(gi, 4)
    p0, p1, p2, p3 = c.split(pi, 4)
    env = dict(g0=g0, g1=g1, g2=g2, g3=g3, p0=p0, p1=p1, p2=p2, p3=p3)

    def e(s, out=None):
        return c.expr(s.format(**env), out=out)
    env['c0'] = e('{g0} | {p0} & CN')
    env['c1'] = e('{g1} | {p1} & {g0} | {p1} & {p0} & CN')
    e('{g2} | {p2} & {g1} | {p2} & {p1} & {g0} | {p2} & {p1} & {p0} & CN', out='C3')
    e('{g3} | {p3} & {g2} | {p3} & {p2} & {g1} | {p3} & {p2} & {p1} & {g0}', out='G')
    c.AND(p0, p1, p2, p3, out='P')
    c.expr('G | P & CN', out='C4')
    carry = c.join(['CN', env['c0'], env['c1'], 'C3'], [1, 1, 1, 1])
    c.mux('LOGIC', [c.XOR('RA', 'SA', carry, width=4), 'FL'], out='F', width=4)
    return c


# ------------------------------------------------------------------ ALU shifter
def shifter_fn(v):
    dst, special, mss = v['DST'], v['SPECIAL'], v['MSS']
    y = ['F0', 'F1', 'F2', 'F3']
    s0o, s0e, s3o, s3e = 'F0', '0', 'F3', '0'
    if special:
        if dst in (0, 2, 6):
            y = ['F1', 'F2', 'F3', 'SIO3' if not mss else 'C4' if dst == 0 else 'F3OVR']
            s0e = '1'
        elif dst == 4:
            s0o, s0e = 'PAR', '1'
        elif dst == 5:
            if mss:
                y[3] = 'S3F3'
            s0o, s0e = 'PAR', '1'
        elif dst in (8, 0xE):
            s3e = '1'
        elif dst in (0xA, 0xC):
            y, s3e = ['SIO0', 'F0', 'F1', 'F2'], '1'
            if mss:
                s3o = 'R3F3' if dst == 0xA else 'NR3F3'
    else:
        if dst in (0, 2):
            y, s0e = (['F1', 'F2', 'SIO3', 'F3'] if mss else ['F1', 'F2', 'F3', 'SIO3']), '1'
        elif dst in (1, 3):
            y, s0e = ['F1', 'F2', 'F3', 'SIO3'], '1'
        elif dst in (4, 5, 6, 7):
            s0o, s0e = 'PAR', '1'
        elif dst in (8, 0xA):
            y, s3e = (['SIO0', 'F0', 'F1', 'F3'] if mss else ['SIO0', 'F0', 'F1', 'F2']), '1'
            if mss:
                s3o = 'F2'
        elif dst in (9, 0xB):
            y, s3e = ['SIO0', 'F0', 'F1', 'F2'], '1'
        elif dst == 0xE:
            y, s3o, s3e = ['SIO0'] * 4, 'SIO0', '1'
        else:
            s3e = '1'
    return dict(Y0=y[0], Y1=y[1], Y2=y[2], Y3=y[3], SIO0_out=s0o, SIO0_oe=s0e,
                SIO3_out=s3o, SIO3_oe=s3e)


def alu_shifter(p, fn=None):
    c = p.circuit('am2903_alu_shifter', 'alu_shifter')
    c.input('DST', 4), c.input('SPECIAL'), c.input('MSS'), c.input('F', 4)
    for n in ('R3', 'S3', 'C3', 'C4', 'SIO0_in', 'SIO3_in'):
        c.input(n)
    c.output('Y', 4)
    for n in ('SIO0_out', 'SIO0_oe', 'SIO3_out', 'SIO3_oe'):
        c.output(n)
    f0, f1, f2, f3 = c.split('F', 4)
    r3f3 = c.XOR('R3', f3)
    cands = [('0', c.const(0)), ('1', c.const(1)), ('F0', f0), ('F1', f1), ('F2', f2),
             ('F3', f3), ('SIO0', 'SIO0_in'), ('SIO3', 'SIO3_in'), ('C4', 'C4'),
             ('F3OVR', c.XOR(f3, 'C3', 'C4')), ('S3F3', c.XOR('S3', f3)),
             ('PAR', c.XOR(f0, f1, f2, f3, 'SIO3_in')), ('R3F3', r3f3),
             ('NR3F3', c.NOT(r3f3))]
    select(c, 'SH', [('DST', 'DST', 4), ('SPECIAL', 'SPECIAL', 1), ('MSS', 'MSS', 1)], cands,
           ['Y0', 'Y1', 'Y2', 'Y3', 'SIO0_out', 'SIO0_oe', 'SIO3_out', 'SIO3_oe'],
           fn or shifter_fn)
    c.join(['Y0', 'Y1', 'Y2', 'Y3'], [1] * 4, out='Y')
    return c


# ------------------------------------------------------------------ flags
def flags_fn(v):
    dst, sp_ok, mss, logic, z = v['DST'], v['SP_OK'], v['MSS'], v['LOGIC'], v['Z']
    cn4, ovr = ('0', '0') if logic else ('C4', 'OVR')
    n = 'F3'
    if sp_ok and mss:
        if dst == 5:
            n = 'F3S3' if z else 'F3'
        elif dst == 8:
            cn4, ovr, n = 'Q32', 'Q21', 'Q3'
        elif dst == 0xA:
            cn4, ovr = 'F32', 'F21'
    return dict(CN4=cn4, G_n_N=n if mss else 'NG', P_n_OVR=ovr if mss else 'NP')


def flags(p):
    c = p.circuit('am2903_flags', 'flags')
    c.input('DST', 4)
    for n in ('SP_OK', 'MSS', 'LOGIC', 'C3', 'C4', 'GRP_G', 'GRP_P', 'Z'):
        c.input(n)
    c.input('F', 3), c.input('S3'), c.input('Q', 3)       # F[3:1], Q[3:1]
    c.output('CN4'), c.output('G_n_N'), c.output('P_n_OVR')
    f1, f2, f3 = c.split('F', 3)
    q1, q2, q3 = c.split('Q', 3)
    cands = [('0', c.const(0)), ('C4', 'C4'), ('OVR', c.XOR('C3', 'C4')),
             ('Q32', c.XOR(q3, q2)), ('Q21', c.XOR(q2, q1)), ('Q3', q3),
             ('F32', c.XOR(f3, f2)), ('F21', c.XOR(f2, f1)), ('F3', f3),
             ('F3S3', c.XOR(f3, 'S3')), ('NG', c.NOT('GRP_G')), ('NP', c.NOT('GRP_P'))]
    select(c, 'FLAGS', [('DST', 'DST', 4), ('SP_OK', 'SP_OK', 1), ('MSS', 'MSS', 1),
                        ('LOGIC', 'LOGIC', 1), ('Z', 'Z', 1)], cands,
           ['CN4', 'G_n_N', 'P_n_OVR'], flags_fn)
    return c


# ------------------------------------------------------------------ zero
def zero_fn(v):
    dst, sp_ok, lss, mss = v['DST'], v['SP_OK'], v['LSS'], v['MSS']
    if not sp_ok:
        z = 'ZY'
    elif dst in (0, 2, 6):
        z = 'Q0' if lss else '1'
    elif dst == 5:
        z = 'S3' if mss else '1'
    elif dst == 8:
        z = 'ZQ'
    elif dst == 0xA:
        z = 'ZQF'
    elif dst in (0xC, 0xE):
        z = 'NSC' if mss else '1'
    else:
        z = 'ZY'
    return dict(Z_out=z)


def zero(p):
    c = p.circuit('am2903_zero', 'zero')
    c.input('DST', 4), c.input('SP_OK'), c.input('LSS'), c.input('MSS'), c.input('Y_PIN', 4)
    c.input('Q', 4), c.input('F', 4), c.input('S3'), c.input('SC'), c.output('Z_out')
    zq = c.NOR(*c.split('Q', 4))
    cands = [('ZY', c.NOR(*c.split('Y_PIN', 4))), ('1', c.const(1)),
             ('Q0', c.bits('Q', 4, [(0, 0)])[0]), ('S3', 'S3'), ('ZQ', zq),
             ('ZQF', c.AND(zq, c.NOR(*c.split('F', 4)))), ('NSC', c.NOT('SC'))]
    select(c, 'ZERO', [('DST', 'DST', 4), ('SP_OK', 'SP_OK', 1), ('LSS', 'LSS', 1),
                       ('MSS', 'MSS', 1)], cands, ['Z_out'], zero_fn)
    return c


# ------------------------------------------------------------------ registers, muxes
def reg(p, name, w):
    c = p.circuit('am2903_' + name, name)
    c.input('CP'), c.input('EN'), c.input('D', w), c.output('Q', w)
    c.add('Register', [('width', w)], label='R', q='Q', d='D', clk='CP', en='EN')
    return c


def ram(p):
    c = p.circuit('am2903_ram', 'ram 16 x 4')
    c.input('CP'), c.input('WE'), c.input('A', 4), c.input('B', 4), c.input('DIN', 4)
    c.output('AOUT', 4), c.output('BOUT', 4)
    c.add('Decoder', [('select', 4)], sel='B', **{'out%d' % k: 'ws%d' % k for k in range(16)})
    words = []
    for k in range(16):
        words.append('r%d' % k)
        c.add('Register', [('width', 4)], label='R%d' % k, q='r%d' % k, d='DIN', clk='CP',
              en=c.AND('WE', 'ws%d' % k))
    c.mux('A', words, out='AOUT', width=4, selw=4)
    c.mux('B', words, out='BOUT', width=4, selw=4)
    return c


def r_mux(p):
    c = p.circuit('am2903_r_mux', 'r_mux')
    c.input('EA'), c.input('RAM_A', 4), c.input('DA', 4), c.output('R', 4)
    c.mux('EA', ['RAM_A', 'DA'], out='R', width=4)
    return c


def s_mux(p):
    c = p.circuit('am2903_s_mux', 's_mux')
    c.input('I0'), c.input('OEB_n'), c.input('RAM_B', 4), c.input('DB_in', 4), c.input('Q', 4)
    c.output('DB_out', 4), c.output('DB_oe'), c.output('S', 4)
    c.NOT('OEB_n', out='DB_oe')
    c.add('Buffer', [('width', 4)], out='DB_out', **{'in': 'RAM_B'})
    db = c.mux('DB_oe', ['DB_in', 'RAM_B'], width=4)
    c.mux('I0', [db, 'Q'], out='S', width=4)
    return c


def q_shifter(p):
    c = p.circuit('am2903_q_shifter', 'q_shifter')
    c.input('QOP', 2), c.input('F', 4), c.input('Q', 4), c.input('QIO0_in'), c.input('QIO3_in')
    c.output('QNEXT', 4)
    for n in ('QIO0_out', 'QIO0_oe', 'QIO3_out', 'QIO3_oe'):
        c.output(n)
    lo3, hi3 = c.bits('Q', 4, [(1, 3), (0, 2)])
    c.mux('QOP', ['Q', c.join([lo3, 'QIO3_in'], [3, 1]), c.join(['QIO0_in', hi3], [1, 3]), 'F'],
          out='QNEXT', width=4)
    q0, q3 = c.bits('Q', 4, [(0, 0), (3, 3)])
    c.add('Buffer', out='QIO0_out', **{'in': q0})
    c.add('Buffer', out='QIO3_out', **{'in': q3})
    o0, o1 = c.split('QOP', 2)
    c.expr('%s & ~%s' % (o0, o1), out='QIO0_oe')
    c.expr('%s & ~%s' % (o1, o0), out='QIO3_oe')
    return c


PINS_IN = [('CP', 1), ('I', 9), ('IEN_n', 1), ('A', 4), ('B', 4), ('WE_n', 1), ('EA', 1),
           ('DA', 4), ('OEB_n', 1), ('DB_in', 4), ('CN', 1), ('OEY_n', 1), ('Y_in', 4),
           ('Z_in', 1), ('LSS_n', 1), ('WRITE_MSS_in', 1), ('SIO0_in', 1), ('SIO3_in', 1),
           ('QIO0_in', 1), ('QIO3_in', 1)]
PINS_OUT = [('DB_out', 4), ('DB_oe', 1), ('Y_out', 4), ('Y_oe', 1), ('CN4', 1), ('G_n_N', 1),
            ('P_n_OVR', 1), ('Z_out', 1), ('WRITE_MSS_out', 1), ('WRITE_MSS_oe', 1),
            ('SIO0_out', 1), ('SIO0_oe', 1), ('SIO3_out', 1), ('SIO3_oe', 1),
            ('QIO0_out', 1), ('QIO0_oe', 1), ('QIO3_out', 1), ('QIO3_oe', 1)]


def build():
    p = circ.Project('am2903')
    t = p.circuit('am2903', 'Am2903')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(pla(p), I='I', IEN_n='IEN_n', LSS_n='LSS_n', WRITE_MSS_in='WRITE_MSS_in', DST='dst',
          SPECIAL='special', SP_OK='sp_ok', LSS='lss', MSS='mss', QOP='qop',
          WRITE_MSS_out='WRITE_MSS_out', WRITE_MSS_oe='WRITE_MSS_oe')
    t.NOT('OEY_n', out='Y_oe')
    t.add('Buffer', [('width', 4)], out='Y_out', **{'in': 'y_bus'})
    t.mux('Y_oe', ['Y_in', 'y_bus'], out='y_pin', width=4)
    t.sub(ram(p), CP='CP', WE=t.NOT('WE_n'), A='A', B='B', DIN='y_pin', AOUT='ram_a',
          BOUT='ram_b')
    t.sub(r_mux(p), EA='EA', RAM_A='ram_a', DA='DA', R='r')
    i0, fn = t.bits('I', 9, [(0, 0), (1, 4)])
    t.sub(s_mux(p), I0=i0, OEB_n='OEB_n', RAM_B='ram_b', DB_in='DB_in', Q='q',
          DB_out='DB_out', DB_oe='DB_oe', S='s')
    t.sub(alu(p), FN=fn, I0=i0, SF='dst', Z='Z_in', LSS='lss', R='r', S='s', CN='CN', F='f',
          G='grp_g', P='grp_p', C3='c3', C4='c4', LOGIC='logic_op')
    f31, f3 = t.bits('f', 4, [(1, 3), (3, 3)])
    q31 = t.bits('q', 4, [(1, 3)])[0]
    r3 = t.bits('r', 4, [(3, 3)])[0]
    s3 = t.bits('s', 4, [(3, 3)])[0]
    t.sub(flags(p), DST='dst', SP_OK='sp_ok', MSS='mss', LOGIC='logic_op', C3='c3', C4='c4',
          GRP_G='grp_g', GRP_P='grp_p', Z='Z_in', F=f31, S3=s3, Q=q31, CN4='CN4',
          G_n_N='G_n_N', P_n_OVR='P_n_OVR')
    t.sub(alu_shifter(p), DST='dst', SPECIAL='special', MSS='mss', F='f', R3=r3, S3=s3,
          C3='c3', C4='c4', SIO0_in='SIO0_in', SIO3_in='SIO3_in', Y='y_bus',
          SIO0_out='SIO0_out', SIO0_oe='SIO0_oe', SIO3_out='SIO3_out', SIO3_oe='SIO3_oe')
    t.sub(q_shifter(p), QOP='qop', F='f', Q='q', QIO0_in='QIO0_in', QIO3_in='QIO3_in',
          QNEXT='q_next', QIO0_out='QIO0_out', QIO0_oe='QIO0_oe', QIO3_out='QIO3_out',
          QIO3_oe='QIO3_oe')
    ien = t.NOT('IEN_n')
    t.sub(reg(p, 'q_register', 4), CP='CP', EN=ien, D='q_next', Q='q')
    d0, d1, d2, d3 = t.split('dst', 4)
    sc_en = t.expr('%s & sp_ok & %s & ~%s & (%s ^ %s)' % (ien, d3, d0, d1, d2))
    t.sub(reg(p, 'sign_compare', 1), CP='CP', EN=sc_en, D=t.XOR(r3, f3), Q='sc')
    t.sub(zero(p), DST='dst', SP_OK='sp_ok', LSS='lss', MSS='mss', Y_PIN='y_pin', Q='q',
          F='f', S3=s3, SC='sc', Z_out='Z_out')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    st = model.Slice()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    outs = [n for n, _ in PINS_OUT]
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.STIM, [int(x, 16) for x in line.split()]))
        o, st = model.settle_z(st, dict(s), model.position(s['LSS_n'], s['WRITE_MSS_in']),
                               s['Zext'])
        ins = {n: s[n] for n, _ in PINS_IN if n not in ('CP', 'Z_in')}
        ins['Z_in'] = o['Z_in']
        exp = {n: o[n] for n in outs}
        for n, oe in model.MASKED.items():
            if not o[oe]:
                del exp[n]
        v.row(dict(ins, CP=0, **exp))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2903.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
