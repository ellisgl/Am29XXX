#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29203, block level
(logisim/am29203.circ).

Built like the Am2903's (../../Am2903/tools/am2903_logisim.py), whose RAM,
S multiplexer and registers it reuses under am29203_ names. The PLA, ALU,
ALU shifter, flags, zero logic, Q shifter and R multiplexer are the
Am29203's own: the BCD functions (BCD add and subtract with their decimal
carry correction, BCD <-> binary steps), decrement by two, the DA port as an
output, and the multiprecision conversions with I4 HIGH. Their decoding uses
the same ROM-and-multiplexer scheme, with tables from the RTL case
statements.

The test runs the reference model (tools/am29203_model.py) on its random
stimulus, two rows per clock cycle; Z_in carries the settled Z line.

Usage: LOGISIM_JAR=... am29203_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2903', 'tools'))
import am2903_logisim as base  # noqa: E402
sys.path.insert(0, HERE)
import am29203_model as model  # noqa: E402
circ, select = base.circ, base.select


class Project(circ.Project):
    """Base-generator blocks come out named am29203_<unit>."""
    def circuit(self, name, title=None):
        return super().circuit(name.replace('am2903_', 'am29203_'), title)


# ------------------------------------------------------------------ PLA
def pla_fn(v):
    i = v['I']
    dst = i >> 5
    mp = (i & 0x1F) == 0x10 and dst in (1, 9)
    special = (i & 0x1F) == 0 or mp
    if special:
        qop = 1 if dst in (0, 2, 6) or (dst == 1 and not mp) else \
            2 if dst in (8, 0xA, 0xC, 0xE) or (dst == 9 and not mp) else 0
        write_n = False
    else:
        qop = 1 if dst in (2, 3, 5) else 3 if dst in (6, 7) else 2 if dst in (0xA, 0xB, 0xD) \
            else 0
        write_n = dst in (5, 6, 0xC, 0xD)
    return dict(SPECIAL=str(int(special)), MP=str(int(mp)), QOP0=str(qop & 1),
                QOP1=str(qop >> 1), WRITE_MSS_out=str(int(write_n)))


def pla(p):
    c = p.circuit('am29203_pla', 'pla')
    c.input('I', 9), c.input('LSS_n'), c.input('WRITE_MSS_in')
    c.output('DST', 4), c.output('SPECIAL'), c.output('MP'), c.output('LSS'), c.output('MSS')
    c.output('QOP', 2), c.output('WRITE_MSS_out'), c.output('WRITE_MSS_oe')
    select(c, 'PLA', [('I', 'I', 9)], [('0', c.const(0)), ('1', c.const(1))],
           ['SPECIAL', 'MP', 'QOP0', 'QOP1', 'WRITE_MSS_out'], pla_fn)
    c.join(['QOP0', 'QOP1'], [1, 1], out='QOP')
    c.add('Buffer', [('width', 4)], out='DST', **{'in': c.bits('I', 9, [(5, 8)])[0]})
    c.NOT('LSS_n', out='LSS')
    c.expr('LSS_n & ~WRITE_MSS_in', out='MSS')
    c.NOT('LSS_n', out='WRITE_MSS_oe')
    return c


# ------------------------------------------------------------------ ALU
def alu_fn(v):
    sf, sp = v['SF'], v['SPECIAL']
    if sp and sf in (3, 0xB, 0xD, 0xF):
        ra, sa = {3: ('M2' if v['LSS'] else 'ONES', 'S'), 0xB: ('R', 'S'), 0xD: ('R', 'NS'),
                  0xF: ('NR', 'S')}[sf]
        o = dict(RA=ra, SA=sa, GL='Z0', PL='ONES', LOGIC='0', FL='Z0')
    else:                                  # the Am2903's table; special = FN 0, I0 LOW
        o = base.alu_fn(dict(v, FN=0 if sp else v['FN'], I0=0 if sp else 1))
    o['FO'] = {1: 'TOBIN', 7: 'TOBIN', 9: 'TOBCD', 0xB: 'BCDADD', 0xD: 'BCDSUB',
               0xF: 'BCDSUB'}.get(sf, 'FSUM') if sp else 'FSUM'
    o['C4'] = 'DECC4' if sp and sf == 0xB else 'BINC4'
    return o


def alu(p):
    c = p.circuit('am29203_alu', 'alu')
    c.input('FN', 4), c.input('SPECIAL'), c.input('SF', 4), c.input('Z'), c.input('LSS')
    c.input('R', 4), c.input('S', 4), c.input('CN')
    for o in ('F', 4), ('G', 1), ('P', 1), ('C3', 1), ('C4', 1), ('LOGIC', 1), ('DG', 1), \
            ('DP', 1):
        c.output(*o)
    w4 = {'Z0': c.const(0, 4), 'ONES': c.const(15, 4), 'ONE': c.const(1, 4),
          'M2': c.const(14, 4), 'R': 'R', 'S': 'S', 'NR': c.NOT('R', width=4),
          'NS': c.NOT('S', width=4)}
    w4.update(AND=c.AND('R', 'S', width=4), OR=c.OR('R', 'S', width=4),
              XOR=c.XOR('R', 'S', width=4), XNOR=c.XNOR('R', 'S', width=4),
              NAND=c.NAND('R', 'S', width=4), NOR=c.NOR('R', 'S', width=4),
              NRS=c.AND(w4['NR'], 'S', width=4))
    ctrl = [('FN', 'FN', 4), ('SPECIAL', 'SPECIAL', 1), ('SF', 'SF', 4), ('Z', 'Z', 1),
            ('LSS', 'LSS', 1)]
    lists = {'RA': ['Z0', 'R', 'NR', 'ONE', 'M2', 'ONES'], 'SA': ['S', 'NS', 'Z0'],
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
    binc4 = c.expr('G | P & CN')
    e('{p0} & {p3} | {p0} & {g2} | {p0} & {g1} & {p2}', out='DP')
    e('{g3} | {g0} & {g1} & {p2} | {g0} & {g2} | {p1} & {g2} | {p3} & ({p1} | {p2} | {g0})',
      out='DG')
    decc4 = c.expr('DG | DP & CN')
    carry = c.join(['CN', env['c0'], env['c1'], 'C3'], [1, 1, 1, 1])
    fsum = c.XOR('RA', 'SA', carry, width=4)
    six = c.const(6, 4)
    plus6 = c.tmp('p6')
    c.add('Adder', [('width', 4)], a=fsum, b=six, out=plus6)
    minus6 = c.tmp('m6')
    c.add('Subtractor', [('width', 4)], a=fsum, b=six, out=minus6)
    s3 = c.bits('S', 4, [(3, 3)])[0]
    sm3, sp3 = c.tmp('sm3'), c.tmp('sp3')
    c.add('Subtractor', [('width', 4)], a='S', b=c.const(3, 4), out=sm3)
    c.add('Adder', [('width', 4)], a='S', b=c.const(3, 4), out=sp3)
    gt4 = c.tmp('gt4')
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='S', b=c.const(4, 4), gt=gt4)
    fo = {'FSUM': fsum, 'TOBIN': c.mux(s3, ['S', sm3], width=4),
          'TOBCD': c.mux(gt4, ['S', sp3], width=4),
          'BCDADD': c.mux(decc4, [fsum, plus6], width=4),
          'BCDSUB': c.mux(binc4, [minus6, fsum], width=4)}
    select(c, 'ALU', ctrl, list(fo.items()), ['FO'], alu_fn, width=4)
    select(c, 'ALU', ctrl, [('BINC4', binc4), ('DECC4', decc4)], ['C4'], alu_fn)
    c.mux('LOGIC', ['FO', 'FL'], out='F', width=4)
    return c


# ------------------------------------------------------------------ ALU shifter
def shifter_fn(v):
    dst = v['DST']
    if v['SPECIAL'] and dst in (1, 9, 3, 7, 0xB, 0xD, 0xF):
        y, s0o, s0e, s3o, s3e = ['F0', 'F1', 'F2', 'F3'], 'F0', '0', 'F3', '0'
        if dst == 1:
            y, s0e = ['F1', 'F2', 'F3', 'SIO3'], '1'
        elif dst == 9:
            y, s3e = ['SIO0', 'F0', 'F1', 'F2'], '1'
        elif dst in (3, 7):
            s0o, s0e = 'PAR', '1'
        else:
            s3o, s3e = '0', '1'
        return dict(Y0=y[0], Y1=y[1], Y2=y[2], Y3=y[3], SIO0_out=s0o, SIO0_oe=s0e,
                    SIO3_out=s3o, SIO3_oe=s3e)
    return base.shifter_fn(v)


# ------------------------------------------------------------------ flags
def flags_fn(v):
    o = base.flags_fn(v)
    bcd_add = v['SP_OK'] and v['DST'] == 0xB
    if bcd_add:
        o['G_n_N'] = 'NDG'
        o['P_n_OVR'] = 'NDP'
    if v['MP']:
        o['CN4'] = o['P_n_OVR'] = '0'
    return o


def flags(p):
    c = p.circuit('am29203_flags', 'flags')
    c.input('DST', 4)
    for n in ('SP_OK', 'MP', 'DG', 'DP', 'MSS', 'LOGIC', 'C3', 'C4', 'GRP_G', 'GRP_P', 'Z'):
        c.input(n)
    c.input('F', 3), c.input('S3'), c.input('Q', 3)
    c.output('CN4'), c.output('G_n_N'), c.output('P_n_OVR')
    f1, f2, f3 = c.split('F', 3)
    q1, q2, q3 = c.split('Q', 3)
    cands = [('0', c.const(0)), ('C4', 'C4'), ('OVR', c.XOR('C3', 'C4')),
             ('Q32', c.XOR(q3, q2)), ('Q21', c.XOR(q2, q1)), ('Q3', q3),
             ('F32', c.XOR(f3, f2)), ('F21', c.XOR(f2, f1)), ('F3', f3),
             ('F3S3', c.XOR(f3, 'S3')), ('NG', c.NOT('GRP_G')), ('NP', c.NOT('GRP_P')),
             ('NDG', c.NOT('DG')), ('NDP', c.NOT('DP'))]
    select(c, 'FLAGS', [('DST', 'DST', 4), ('SP_OK', 'SP_OK', 1), ('MSS', 'MSS', 1),
                        ('LOGIC', 'LOGIC', 1), ('Z', 'Z', 1), ('MP', 'MP', 1)], cands,
           ['CN4', 'G_n_N', 'P_n_OVR'], flags_fn)
    return c


# ------------------------------------------------------------------ zero
def zero_fn(v):
    if v['OEY_n']:
        return dict(Z_out='1')
    if v['SP_OK'] and v['DST'] == 9:
        return dict(Z_out='ZQ')
    return base.zero_fn(v)


def zero(p):
    c = p.circuit('am29203_zero', 'zero')
    c.input('DST', 4), c.input('SP_OK'), c.input('LSS'), c.input('MSS'), c.input('Y_PIN', 4)
    c.input('Q', 4), c.input('F', 4), c.input('S3'), c.input('SC'), c.input('OEY_n')
    c.output('Z_out')
    zq = c.NOR(*c.split('Q', 4))
    cands = [('ZY', c.NOR(*c.split('Y_PIN', 4))), ('1', c.const(1)),
             ('Q0', c.bits('Q', 4, [(0, 0)])[0]), ('S3', 'S3'), ('ZQ', zq),
             ('ZQF', c.AND(zq, c.NOR(*c.split('F', 4)))), ('NSC', c.NOT('SC'))]
    select(c, 'ZERO', [('DST', 'DST', 4), ('SP_OK', 'SP_OK', 1), ('LSS', 'LSS', 1),
                       ('MSS', 'MSS', 1), ('OEY_n', 'OEY_n', 1)], cands, ['Z_out'], zero_fn)
    return c


def q_shifter(p):
    c = p.circuit('am29203_q_shifter', 'q_shifter')
    c.input('QOP', 2), c.input('QIO0_DRIVE'), c.input('F', 4), c.input('Q', 4)
    c.input('QIO0_in'), c.input('QIO3_in')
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
    c.expr('%s & ~%s | QIO0_DRIVE' % (o0, o1), out='QIO0_oe')
    c.expr('%s & ~%s' % (o1, o0), out='QIO3_oe')
    return c


def r_mux(p):
    c = p.circuit('am29203_r_mux', 'r_mux')
    c.input('EA'), c.input('RAM_A', 4), c.input('DA_in', 4)
    c.output('DA_out', 4), c.output('DA_oe'), c.output('R', 4)
    c.NOT('EA', out='DA_oe')
    c.add('Buffer', [('width', 4)], out='DA_out', **{'in': 'RAM_A'})
    c.mux('EA', ['RAM_A', 'DA_in'], out='R', width=4)
    return c


PINS_IN = [(('DA_in', 4) if n == 'DA' else (n, w)) for n, w in base.PINS_IN]
PINS_OUT = base.PINS_OUT[:4] + [('DA_out', 4), ('DA_oe', 1)] + base.PINS_OUT[4:]


def build():
    p = Project('am29203')
    t = p.circuit('am29203', 'Am29203')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(pla(p), I='I', LSS_n='LSS_n', WRITE_MSS_in='WRITE_MSS_in', DST='dst',
          SPECIAL='special', MP='mp', LSS='lss', MSS='mss', QOP='qop',
          WRITE_MSS_out='WRITE_MSS_out', WRITE_MSS_oe='WRITE_MSS_oe')
    t.NOT('OEY_n', out='Y_oe')
    t.add('Buffer', [('width', 4)], out='Y_out', **{'in': 'y_bus'})
    t.mux('Y_oe', ['Y_in', 'y_bus'], out='y_pin', width=4)
    t.sub(base.ram(p), CP='CP', WE=t.NOR('WE_n', 'IEN_n'), A='A', B='B', DIN='y_pin',
          AOUT='ram_a', BOUT='ram_b')
    t.sub(r_mux(p), EA='EA', RAM_A='ram_a', DA_in='DA_in', DA_out='DA_out', DA_oe='DA_oe',
          R='r')
    i0, fn = t.bits('I', 9, [(0, 0), (1, 4)])
    t.sub(base.s_mux(p), I0=i0, OEB_n='OEB_n', RAM_B='ram_b', DB_in='DB_in', Q='q',
          DB_out='DB_out', DB_oe='DB_oe', S='s')
    t.sub(alu(p), FN=fn, SPECIAL='special', SF='dst', Z='Z_in', LSS='lss', R='r', S='s',
          CN='CN', F='f', G='grp_g', P='grp_p', C3='c3', C4='c4', LOGIC='logic_op', DG='dg',
          DP='dp')
    f31, f3 = t.bits('f', 4, [(1, 3), (3, 3)])
    q31 = t.bits('q', 4, [(1, 3)])[0]
    r3 = t.bits('r', 4, [(3, 3)])[0]
    s3 = t.bits('s', 4, [(3, 3)])[0]
    t.sub(flags(p), DST='dst', SP_OK='special', MP='mp', DG='dg', DP='dp', MSS='mss',
          LOGIC='logic_op', C3='c3', C4='c4', GRP_G='grp_g', GRP_P='grp_p', Z='Z_in', F=f31,
          S3=s3, Q=q31, CN4='CN4', G_n_N='G_n_N', P_n_OVR='P_n_OVR')
    t.sub(base.alu_shifter(p, shifter_fn), DST='dst', SPECIAL='special', MSS='mss', F='f',
          R3=r3, S3=s3, C3='c3', C4='c4', SIO0_in='SIO0_in', SIO3_in='SIO3_in', Y='y_bus',
          SIO0_out='SIO0_out', SIO0_oe='SIO0_oe', SIO3_out='SIO3_out', SIO3_oe='SIO3_oe')
    d0, d1, d2, d3 = t.split('dst', 4)
    t.sub(q_shifter(p), QOP='qop', QIO0_DRIVE=t.expr('mp & %s & ~%s' % (d0, d3)), F='f',
          Q='q', QIO0_in='QIO0_in', QIO3_in='QIO3_in', QNEXT='q_next', QIO0_out='QIO0_out',
          QIO0_oe='QIO0_oe', QIO3_out='QIO3_out', QIO3_oe='QIO3_oe')
    ien = t.NOT('IEN_n')
    t.sub(base.reg(p, 'q_register', 4), CP='CP', EN=ien, D='q_next', Q='q')
    sc_en = t.expr('%s & special & %s & ~%s & (%s ^ %s)' % (ien, d3, d0, d1, d2))
    t.sub(base.reg(p, 'sign_compare', 1), CP='CP', EN=sc_en, D=t.XOR(r3, f3), Q='sc')
    t.sub(zero(p), DST='dst', SP_OK='special', LSS='lss', MSS='mss', Y_PIN='y_pin', Q='q',
          F='f', S3=s3, SC='sc', OEY_n='OEY_n', Z_out='Z_out')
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
        s['DA_in'] = s['DA']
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
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29203.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
