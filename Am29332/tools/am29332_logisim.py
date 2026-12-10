#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29332, block level
(logisim/am29332.circ).

One subcircuit per RTL module (rtl/am29332_<unit>.v). The ALU's instruction
case statement becomes control ROMs addressed by the opcode and byte width
(OP, BWC): each holds one control field, or the number of the multiplexer
input that picks a value among the datapath signals (operands, adder sum,
Booth sum, priority code, field merge, flag candidates). The tables are
written from the RTL case statement (alu_ctrl below). The datapath is
adders, shifters, comparators and gates; the decimal nibble carries of
ncarry/nborrow are a per-nibble adder chain.

The test runs the reference model (tools/am29332_model.py) on its random
stimulus, two rows per cycle (outputs checked with CP LOW). The bus _in pins
carry what tb/tb_am29332.v puts on the lines.

Usage: LOGISIM_JAR=... am29332_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29332_model as model  # noqa: E402

ONES = 0xFFFFFFFF
C_, N_, V_, Z_, L_, M_, S_ = range(7)

# Multiplexer inputs of the ALU's selected values, by name.
CANDS = {
    'R': ['Z', 'X', 'A', 'B', 'STR', 'Q', 'NA', 'NB', 'NFLAG', 'OR', 'XOR', 'AND', 'XNOR', 'PRIO',
          'SUM', 'FSUM', 'EXTBIT', 'SETRST', 'FIELD', 'FUN', 'EXTF', 'PMASK', 'UMUL'],
    'AA': ['Z', 'X', 'A', 'B'],
    'BB': ['B', 'NB', 'NA', 'NX', 'C1', 'C2', 'C4', 'NC1', 'NC2', 'NC4', 'BCD', 'NBCD', 'MA',
           'QA', 'REMB', 'QUOB'],
    'CI': ['0', '1', 'CIN', 'CINB', 'MF', 'QAC', 'REMC'],
    'YF': ['0', '1', 'LIN', 'NFLAG', 'QMSB'],
    'QF0': ['0', '1', 'X0', 'LIN', 'FS0', 'QB1', 'QBS', 'QBU'],
    'QF1': ['0', 'FS1'],
    'FC': ['0', 'COUT', 'COUTB', 'NCRM', 'NNCRMB', 'C32'],
    'FV': ['0', 'OVF', 'NCRV', 'XMSBV'],
    'FL': ['0', 'Q0', 'X0', 'XMSB', 'BMSB', 'FSGN', 'S31', 'R0'],
    'FMF': ['0', '1', 'Q1', 'QB1', 'QBS', 'QBU'],
    'FS': ['0', 'BMSB', 'FSGN'],
    'ZV': ['0', '1', 'NNFLAG', 'XZ', 'ZV5A'],
    'NV': ['0', '1', 'ESGN'],
    'ZSEL': ['BM', 'ONES', 'FM', 'FSEL'],
    'FX': ['NB', 'B', 'NA', 'A', 'OR', 'XOR', 'AND', 'NXS', 'XS', 'XSOR', 'XSXOR', 'XSAND'],
    'FSM': ['FM', 'FSEL'],
    'FMB': ['B', 'Z'],
    'EXS': ['A', 'B', 'STR'],
    'SR': ['SET', 'RST'],
}
# Plain control fields: (name, width).
PLAIN = [('YM', 2), ('YFULL', 1), ('US', 3), ('QM', 3), ('FE', 7), ('ZM', 1), ('NM', 2),
         ('NCE', 1), ('PRE', 1), ('LDST', 1), ('STB', 2), ('SUB', 1), ('FULL', 1), ('SXA', 1),
         ('FIRST', 1)]


def sel_width(n):
    return max(1, (n - 1).bit_length())


def alu_ctrl(op, bwc):
    """The RTL ALU case statement, per (OP, BWC): plain fields and the
    names of the selected multiplexer inputs."""
    d = {k: 0 for k, _ in PLAIN}
    d.update({k: v[0] for k, v in CANDS.items()})
    fe = set()
    xbit = op & 1                                # x = OP[0] ? B : A
    us_x = 0 if xbit else 1
    if op in (0x00, 0x01):
        d.update(R='X', US=4)
        fe |= {Z_, N_}
    elif op in (0x02, 0x03):
        d.update(R='X', US=5, ZSEL='ONES', NM=1)
        fe |= {Z_, N_}
    elif op == 0x04:
        d['R'] = 'STR'
    elif op == 0x05:
        d['R'] = 'Q'
    elif op in (0x06, 0x07):
        d.update(R='X', US=2, QM=1)
        fe |= {Z_, N_}
    elif op == 0x0E:
        d.update(R='A', US=0)
        fe |= {Z_, N_}
    elif op == 0x0F:
        d.update(R='B', US=1)
        fe |= {Z_, N_}
    elif op in (0x1C, 0x1D):
        d.update(R='X', US=3, LDST=1)
        if bwc in (0, 3):
            fe |= {0, 1, 2, 3, 4}
    elif op == 0x08:
        d.update(R='NA', US=1)
        fe |= {Z_, N_}
    elif op == 0x09:
        d.update(R='NB', US=0)
        fe |= {Z_, N_}
    elif op == 0x3C:
        d.update(R='Z', ZM=1, ZV='1', NM=2, NV='0')
        fe |= {Z_, N_}
    elif op == 0x3D:
        d.update(R='NFLAG', ZM=1, ZV='NNFLAG')
        fe |= {Z_}
    elif op in (0x3E, 0x3F, 0x40, 0x41):
        d['R'] = {0x3E: 'OR', 0x3F: 'XOR', 0x40: 'AND', 0x41: 'XNOR'}[op]
        fe |= {Z_, N_}
    elif op in (0x0C, 0x0D):
        d.update(R='PRIO', US=4, ZM=1, ZV='XZ', PRE=1)
        fe |= {Z_}
    elif op in (0x0A, 0x0B) or 0x10 <= op <= 0x1B or 0x42 <= op <= 0x47:
        sub = 0
        if op in (0x0A, 0x0B):
            d.update(AA='Z', BB='NX', CI='1', US=us_x)
            sub = 1
        elif op <= 0x1B:
            corr = {0: '1', 1: '2'}.get(op >> 2 & 3, '4')
            if op & 2:
                d.update(AA='X', BB='C' + corr, CI='0')
            else:
                d.update(AA='X', BB='NC' + corr, CI='1')
                sub = 1
            d['US'] = us_x
        else:
            d.update({0x42: dict(AA='A', BB='B', CI='0'), 0x43: dict(AA='A', BB='B', CI='CIN'),
                      0x44: dict(AA='A', BB='NB', CI='1'), 0x45: dict(AA='A', BB='NB', CI='CINB'),
                      0x46: dict(AA='B', BB='NA', CI='1'),
                      0x47: dict(AA='B', BB='NA', CI='CINB')}[op])
            sub = int(op >= 0x44)
        d.update(R='SUM', FC='COUT' if op in (0x42, 0x43) else 'COUTB', FV='OVF', NCE=1,
                 SUB=sub)
        fe |= {C_, V_, Z_, N_}
    elif 0x48 <= op <= 0x4B:
        if not op & 2:
            d.update(AA='X', BB='BCD', CI='0', FC='NCRM')
        else:
            d.update(AA='X', BB='NBCD', CI='1', FC='NNCRMB')
        d.update(R='SUM', US=us_x, FV='NCRV')
        fe |= {C_, V_, Z_, N_}
    elif 0x20 <= op <= 0x2F:
        k = op >> 2 & 3
        d.update(R='X', YM=1, US=us_x, YF=['0', '1', 'LIN', 'NFLAG'][k])
        fe |= {Z_, N_, L_}
        if k in (0, 1):
            d.update(NM=2, NV=str(k))
        if op & 2:
            d.update(QM=2, QF0='X0', FL='Q0')
        else:
            d['FL'] = 'X0'
    elif 0x30 <= op <= 0x3B:
        fsgn = {0: '0', 1: '1'}.get(op >> 2 & 3, 'LIN')
        d.update(R='X', YM=2, US=us_x, FL='XMSB', FV='XMSBV')
        if op & 2:
            d.update(YF='QMSB', QM=3, QF0=fsgn)
        else:
            d['YF'] = fsgn
        fe |= {Z_, N_, L_, V_}
    elif op in (0x5B, 0x5C, 0x5E, 0x5F):
        d.update(R='FSUM', YM=3, US=0, QM=4, QF0='FS0', QF1='FS1', FMF='Q1',
                 SXA=int(op in (0x5E, 0x5F)), FIRST=int(op in (0x5B, 0x5F)))
        fe |= {M_}
    elif op == 0x5D:
        d.update(R='UMUL', AA='A', BB='B', CI='0')
        fe |= {Z_}
    elif op in (0x4E, 0x4F):
        d.update(R='B', YM=2, YF='QMSB', FL='BMSB', QM=3)
        fe |= {Z_, N_, L_, M_, S_}
        if op == 0x4E:
            d.update(QF0='QB1', FMF='QB1', FS='BMSB')
        else:
            d.update(QF0='0', FMF='1', FS='0')
    elif op in (0x50, 0x51, 0x54, 0x55, 0x53, 0x57):
        d.update(AA='B', BB='MA', CI='CIN' if op in (0x53, 0x57) else 'MF', FC='COUT', R='SUM')
        fe |= {C_, Z_}
        if op == 0x50:
            d.update(YM=2, YF='QMSB', QM=3, QF0='QBS', FMF='QBS', FL='FSGN')
            fe |= {M_, L_, N_}
        elif op == 0x51:
            d.update(QM=3, QF0='1', FMF='QBS')
            fe |= {M_, N_}
        elif op == 0x54:
            d.update(YM=2, YF='QMSB', QM=3, QF0='QBU', FMF='QBU', FL='FSGN', FS='FSGN')
            fe |= {M_, L_, S_}
        elif op == 0x55:
            d.update(QM=3, QF0='QBU', FMF='QBU', FS='0', NM=2, NV='ESGN')
            fe |= {M_, S_, N_}
        elif op == 0x53:
            d.update(YM=2, YF='LIN', QM=5, QF0='QBS', FMF='QBS', FL='FSGN')
            fe |= {M_, L_}
        else:
            d.update(YM=2, YF='LIN', QM=5, QF0='QBU', FMF='QBU', FL='FSGN', FS='FSGN')
            fe |= {M_, L_, S_}
    elif op in (0x52, 0x56):
        d.update(AA='B', BB='MA', CI='CIN' if op == 0x56 else 'MF', FULL=1, R='SUM', YM=2,
                 YFULL=1, US=6, YF='QMSB' if op == 0x52 else 'LIN', FC='C32', FL='S31',
                 ZSEL='ONES')
        if op == 0x52:
            d.update(QM=3, QF0='0')
        fe |= {C_, L_, Z_}
    elif op == 0x5A:
        d.update(AA='B', BB='QA', CI='QAC', R='SUM', ZM=1, ZV='ZV5A')
        fe |= {Z_}
    elif op == 0x58:
        d.update(AA='B', BB='REMB', CI='REMC', R='SUM', FC='COUT')
        fe |= {C_}
    elif op == 0x59:
        d.update(AA='B', BB='QUOB', CI='0', R='SUM', FC='COUT', FV='OVF')
        fe |= {C_, V_}
    elif 0x60 <= op <= 0x65:
        d.update(R='FUN', US=6, ZSEL='ONES', NM=1)
        fe |= {Z_, N_}
    elif op in (0x66, 0x67, 0x7E):
        d.update(R='EXTBIT', EXS={0x66: 'A', 0x67: 'B', 0x7E: 'STR'}[op], US=6, ZSEL='ONES',
                 FL='R0')
        fe |= {Z_, L_}
    elif 0x68 <= op <= 0x6B:
        d.update(R='SETRST', SR='RST' if op & 2 else 'SET', US=6, ZM=1,
                 ZV='1' if op & 2 else '0', NM=1)
        fe |= {Z_, N_}
    elif op in (0x6C, 0x6D):
        d.update(STB=2 if op & 1 else 1, US=6)
    elif op in (0x6E, 0x6F, 0x71, 0x73, 0x75, 0x77, 0x79):
        d.update(R='FIELD', FX={0x6E: 'NB', 0x6F: 'B', 0x71: 'NA', 0x73: 'A', 0x75: 'OR',
                                0x77: 'XOR', 0x79: 'AND'}[op], FSM='FM', FMB='B', US=6,
                 ZSEL='FM', NM=1)
        fe |= {Z_, N_}
    elif op in (0x70, 0x72, 0x74, 0x76, 0x78, 0x7A, 0x7B):
        d.update(R='FIELD', FX={0x70: 'NXS', 0x74: 'XSOR', 0x76: 'XSXOR',
                                0x78: 'XSAND'}.get(op, 'XS'),
                 FSM='FSEL', FMB='Z' if op in (0x7A, 0x7B) else 'B', US=6, ZSEL='FSEL', NM=1)
        fe |= {Z_, N_}
    elif op in (0x7C, 0x7D):
        d.update(R='EXTF', US=6, ZSEL='ONES', NM=1)
        fe |= {Z_, N_}
    elif op == 0x7F:
        d.update(R='PMASK', US=6)
    else:
        d['R'] = 'B'                             # undefined opcodes
    d['FE'] = sum(1 << b for b in fe)
    return d


def control_roms(c, addr, aw, fields, fn):
    """Pack fields [(name, width)] into ROMs of at most 32 bits, tables from
    fn(address) -> {name: value}; one output net per field."""
    rom, used = [], 0
    groups = []
    for f in fields:
        if used + f[1] > 32:
            groups.append(rom)
            rom, used = [], 0
        rom.append(f)
        used += f[1]
    groups.append(rom)
    words = [fn(a) for a in range(1 << aw)]
    for g, grp in enumerate(groups):
        w = sum(n for _, n in grp)
        table = []
        for v in words:
            x, lo = 0, 0
            for name, n in grp:
                x |= v[name] << lo
                lo += n
            table.append(x)
        word = c.rom(addr, c.tmp('ctl'), aw, w, table, label='CTL%d' % g)
        lo, ranges = 0, []
        for _, n in grp:
            ranges.append((lo, lo + n - 1))
            lo += n
        for (name, n), part in zip(grp, c.bits(word, w, ranges)):
            c.add('Buffer', [('width', n)], out=name, **{'in': part})


def at_msb(c, net, bwc, off=0):
    """net[MSB - off]: MSB is 31, 7, 15 or 23 for BWC 0..3."""
    return c.mux(bwc, c.bits(net, 32, [(b - off, b - off) for b in (31, 7, 15, 23)]))


def alu(p):
    c = p.circuit('am29332_alu', 'alu')
    c.input('OP', 7), c.input('BWC', 2), c.input('BM', 32), c.input('MSB', 5)
    for n in ('A', 'B', 'Q', 'STR'):
        c.input(n, 32)
    c.input('CIN'), c.input('LIN'), c.input('BOROW'), c.input('POS', 6)
    for n in ('FUN', 'FM', 'FM0'):
        c.input(n, 32)
    outs = [('R', 34), ('YM', 2), ('YF', 1), ('YFULL', 1), ('US', 3), ('QM', 3), ('QF', 2),
            ('FE', 7), ('FC', 1), ('FV', 1), ('FL', 1), ('FMF', 1), ('FS', 1), ('ZM', 1),
            ('ZV', 1), ('ZSEL', 32), ('NM', 2), ('NV', 1), ('NCE', 1), ('NCV', 8), ('PRE', 1),
            ('PRV', 5), ('LDST', 1), ('STB', 2)]
    for n, w in outs:
        c.output(n, w)

    # ---- control ROMs
    selected = [(k, sel_width(len(v))) for k, v in CANDS.items()]
    sel_name = {k: 's_' + k for k in CANDS}

    def ctl(a):
        d = alu_ctrl(a & 0x7F, a >> 7)
        v = {k: d[k] for k, _ in PLAIN if k not in ('YM', 'YFULL', 'US', 'QM', 'FE', 'ZM',
                                                    'NM', 'NCE', 'PRE', 'LDST', 'STB')}
        v.update({n: d[n] for n in ('YM', 'YFULL', 'US', 'QM', 'FE', 'ZM', 'NM', 'NCE', 'PRE',
                                    'LDST', 'STB')})
        v.update({sel_name[k]: CANDS[k].index(d[k]) for k in CANDS})
        return v
    control_roms(c, c.join(['OP', 'BWC'], [7, 2]), 9,
                 PLAIN + [(sel_name[k], w) for k, w in selected], ctl)

    def pick(field, nets, width=1, out=None):
        names = CANDS[field]
        sw = sel_width(len(names))
        ins = [nets[n] for n in names] + [nets[names[0]]] * ((1 << sw) - len(names))
        return c.mux(sel_name[field], ins, out=out, width=width, selw=sw)

    # ---- datapath signals
    z32, ones = c.const(0, 32), c.const(ONES, 32)
    op0 = c.bits('OP', 7, [(0, 0)])[0]
    X = c.mux(op0, ['A', 'B'], out='X', width=32)
    NA, NB, NX = (c.NOT(n, width=32) for n in ('A', 'B', 'X'))
    nflag, zflag, mflag, sflag, *ncr = c.bits('STR', 32, [(b, b) for b in
                                                          (17, 19, 21, 22) + tuple(range(24, 32))])
    xmsb, amsb, bmsb, qmsb = (at_msb(c, n, 'BWC') for n in ('X', 'A', 'B', 'Q'))
    xmsb1 = at_msb(c, 'X', 'BWC', 1)
    ncrm = c.mux('BWC', [ncr[7], ncr[1], ncr[3], ncr[5]])
    ncrm1 = c.mux('BWC', [ncr[6], ncr[0], ncr[2], ncr[4]])
    ma = c.mux(mflag, ['A', NA], width=32)
    qac = c.XOR(qmsb, sflag)
    zns = c.XOR(zflag, nflag, sflag)
    bcd = c.join([x for k in range(8) for x in (c.const(0), ncr[k], ncr[k], c.const(0))],
                 [1] * 32)

    # ---- adder: sum = (aa & M) + (bb & M) + ci
    aa = pick('AA', {'Z': z32, 'X': X, 'A': 'A', 'B': 'B'}, 32, out='AA')
    bbn = {'B': 'B', 'NB': NB, 'NA': NA, 'NX': NX, 'C1': c.const(1, 32), 'C2': c.const(2, 32),
           'C4': c.const(4, 32), 'NC1': c.const(ONES ^ 1, 32), 'NC2': c.const(ONES ^ 2, 32),
           'NC4': c.const(ONES ^ 4, 32), 'BCD': bcd, 'NBCD': c.NOT(bcd, width=32), 'MA': ma,
           'QA': c.mux(qac, ['A', NA], width=32), 'REMB': c.mux(zns, [z32, ma], width=32),
           'QUOB': c.mux(zns, [z32, c.mux(mflag, [ones, c.const(1, 32)], width=32)],
                         width=32)}
    bb = pick('BB', bbn, 32, out='BB')
    ci = pick('CI', {'0': c.const(0), '1': c.const(1), 'CIN': 'CIN',
                     'CINB': c.XOR('CIN', 'BOROW'), 'MF': mflag, 'QAC': qac,
                     'REMC': c.AND(zns, mflag)}, out='CI')
    msk = c.mux('FULL', ['BM', ones], width=32)
    c.add('Adder', [('width', 32)], a=c.AND(aa, msk, width=32), b=c.AND(bb, msk, width=32),
          cin=ci, out='S', cout='C32')
    s7, s8, s15, s16, s23, s24, s31 = c.bits('S', 32, [(b, b) for b in (7, 8, 15, 16, 23, 24,
                                                                           31)])
    cout = c.mux('BWC', ['C32', s8, s16, s24], out='COUT')
    fsgn = c.mux('BWC', [s31, s7, s15, s23], out='FSGN')
    cmsb = c.XOR(at_msb(c, aa, 'BWC'), at_msb(c, bb, 'BWC'), fsgn)
    esgn = c.XOR(sflag, mflag, cout, out='ESGN')
    sum34 = c.join(['S', 'C32', c.const(0)], [32, 1, 1])

    # ---- decimal nibble carries of the unmasked aa + bb + ci (ncarry / nborrow)
    an, bn = c.bits(aa, 32, [(4 * k, 4 * k + 3) for k in range(8)]), \
        c.bits(bb, 32, [(4 * k, 4 * k + 3) for k in range(8)])
    carry, dp, ncv = ci, c.const(0), []
    for k in range(8):
        ab, abc, t = c.tmp('ab'), c.tmp('abc'), c.tmp('t')
        c.add('Adder', [('width', 4)], a=an[k], b=bn[k], cin=c.const(0), out=ab, cout=abc)
        ab5 = c.join([ab, abc], [4, 1])
        c.add('Adder', [('width', 5)], a=ab5, b=c.const(0, 5), cin=carry, out=t)
        gt9, eq9 = c.tmp('gt'), c.tmp('eq')
        c.add('Comparator', [('width', 5), ('mode', 'unsigned')], a=t, b=c.const(9, 5), gt=gt9)
        c.add('Comparator', [('width', 5), ('mode', 'unsigned')], a=ab5, b=c.const(9, 5),
              eq=eq9)
        dk = c.OR(gt9, c.AND(eq9, dp, c.NOT(carry)))
        nxt = c.bits(t, 5, [(4, 4)])[0]
        ncv.append(c.mux('SUB', [dk, c.NOT(nxt)]))
        carry, dp = nxt, dk
    c.join(ncv, [1] * 8, out='NCV')

    # ---- Booth step: base + {0, a, 2a, -a, -2a} by {Q1, Q0, M}
    bm34 = c.join(['BM', c.const(0, 2)], [32, 2])
    nbm34 = c.NOT(bm34, width=34)
    ext_a = c.AND('SXA', amsb)
    a34 = c.OR(c.join([c.AND('A', 'BM', width=32), c.const(0, 2)], [32, 2]),
               c.AND(nbm34, c.join([ext_a] * 34, [1] * 34), width=34), width=34)
    b34 = c.OR(c.join([c.AND('B', 'BM', width=32), c.const(0, 2)], [32, 2]),
               c.AND(nbm34, c.join([bmsb] * 34, [1] * 34), width=34), width=34)
    a2 = c.join([c.const(0), c.bits(a34, 34, [(0, 32)])[0]], [1, 33])
    na1, na2 = c.tmp('na1'), c.tmp('na2')
    z34 = c.const(0, 34)
    c.add('Subtractor', [('width', 34)], a=z34, b=a34, out=na1)
    c.add('Subtractor', [('width', 34)], a=z34, b=a2, out=na2)
    q0, q1 = c.bits('Q', 32, [(0, 0), (1, 1)])
    idx = c.join([c.AND(mflag, c.NOT('FIRST')), q0, q1], [1, 1, 1])
    addend = c.mux(idx, [z34, a34, a34, a2, na2, na1, na1, z34], width=34)
    c.add('Adder', [('width', 34)], a=c.mux('FIRST', [b34, z34], width=34), b=addend,
          out='FSUM')
    fs0, fs1 = c.bits('FSUM', 34, [(0, 0), (1, 1)])

    # ---- priority code of x & BM: MSB - (highest set bit below MSB)
    xm = c.AND('X', 'BM', width=32)
    c.add('Comparator', [('width', 32), ('mode', 'unsigned')], a=xm, b=z32, eq='XZ')
    below = c.AND(xm, c.join([c.bits('BM', 32, [(1, 31)])[0], c.const(0)], [31, 1]),
                  width=32)
    yb = c.bits(below, 32, [(k, k) for k in range(31)])          # bit 31: never below MSB
    h = c.const(0, 5)
    for k in range(1, 31):
        h = c.mux(yb[k], [h, c.const(k, 5)], width=5)
    pd = c.tmp('pd')
    c.add('Subtractor', [('width', 5)], a='MSB', b=h, out=pd)
    c.mux(c.AND(c.OR(*yb), c.NOT(xmsb)), [c.const(0, 5), pd], out='PRV', width=5)

    # ---- bit and field operations
    pos40, pos5 = c.bits('POS', 6, [(0, 4), (5, 5)])
    xe = pick('EXS', {'A': 'A', 'B': 'B', 'STR': 'STR'}, 32)
    r0 = c.XOR(c.mux(pos40, c.split(xe, 32), selw=5), pos5, out='R0')
    bitm = c.tmp('bitm')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=bitm, dist=pos40,
          **{'in': c.const(1, 32)})
    setrst = pick('SR', {'SET': c.OR('X', bitm, width=32),
                         'RST': c.AND('X', c.NOT(bitm, width=32), width=32)}, 32)
    fsel = c.mux(pos5, ['FM', 'FM0'], out='FSEL', width=32)
    orab, xorab, andab = (c.gate(g, ['A', 'B'], width=32) for g in ('OR Gate', 'XOR Gate',
                                                                     'AND Gate'))
    fx = pick('FX', {'NB': NB, 'B': 'B', 'NA': NA, 'A': 'A', 'OR': orab, 'XOR': xorab,
                     'AND': andab, 'NXS': c.NOT('FUN', width=32), 'XS': 'FUN',
                     'XSOR': c.OR('FUN', 'B', width=32), 'XSXOR': c.XOR('FUN', 'B', width=32),
                     'XSAND': c.AND('FUN', 'B', width=32)}, 32)
    selm = pick('FSM', {'FM': 'FM', 'FSEL': fsel}, 32)
    mb = pick('FMB', {'B': 'B', 'Z': z32}, 32)
    field = c.OR(c.AND(fx, selm, width=32), c.AND(mb, c.NOT(selm, width=32), width=32),
                 width=32)

    def z34x(n):
        return c.join([n, c.const(0, 2)], [32, 2])
    rn = {'Z': z34, 'X': z34x('X'), 'A': z34x('A'), 'B': z34x('B'), 'STR': z34x('STR'),
          'Q': z34x('Q'), 'NA': z34x(NA), 'NB': z34x(NB),
          'NFLAG': c.join([nflag] * 34, [1] * 34), 'OR': z34x(orab), 'XOR': z34x(xorab),
          'AND': z34x(andab), 'XNOR': z34x(c.XNOR('A', 'B', width=32)),
          'PRIO': c.join(['PRV', c.const(0, 29)], [5, 29]), 'SUM': sum34, 'FSUM': 'FSUM',
          'EXTBIT': c.join(['R0', c.const(0, 33)], [1, 33]), 'SETRST': z34x(setrst),
          'FIELD': z34x(field), 'FUN': z34x('FUN'), 'EXTF': z34x(c.AND('FUN', 'FM0', width=32)),
          'PMASK': z34x(c.mux(pos5, ['FM', c.NOT('FM', width=32)], width=32)),
          'UMUL': c.mux(mflag, [z34x('B'), sum34], width=34)}
    pick('R', rn, 34, out='R')

    # ---- flag values
    x0 = c.bits('X', 32, [(0, 0)])[0]
    qb1 = c.XNOR(amsb, bmsb)
    qbs = c.XNOR(amsb, fsgn)
    qbu = c.NOT(esgn)
    k0, k1 = c.const(0), c.const(1)
    pick('YF', {'0': k0, '1': k1, 'LIN': 'LIN', 'NFLAG': nflag, 'QMSB': qmsb}, out='YF')
    qf0 = pick('QF0', {'0': k0, '1': k1, 'X0': x0, 'LIN': 'LIN', 'FS0': fs0, 'QB1': qb1,
                       'QBS': qbs, 'QBU': qbu})
    qf1 = pick('QF1', {'0': k0, 'FS1': fs1})
    c.join([qf0, qf1], [1, 1], out='QF')
    pick('FC', {'0': k0, 'COUT': cout, 'COUTB': c.XOR(cout, 'BOROW'), 'NCRM': ncrm,
                'NNCRMB': c.XNOR(ncrm, 'BOROW'), 'C32': 'C32'}, out='FC')
    pick('FV', {'0': k0, 'OVF': c.XOR(cmsb, cout), 'NCRV': c.XOR(ncrm, ncrm1),
                'XMSBV': c.XOR(xmsb, xmsb1)}, out='FV')
    pick('FL', {'0': k0, 'Q0': q0, 'X0': x0, 'XMSB': xmsb, 'BMSB': bmsb, 'FSGN': fsgn,
                'S31': s31, 'R0': 'R0'}, out='FL')
    pick('FMF', {'0': k0, '1': k1, 'Q1': q1, 'QB1': qb1, 'QBS': qbs, 'QBU': qbu}, out='FMF')
    pick('FS', {'0': k0, 'BMSB': bmsb, 'FSGN': fsgn}, out='FS')
    sz = c.tmp('sz')
    c.add('Comparator', [('width', 32), ('mode', 'unsigned')], a=c.AND('S', 'BM', width=32),
          b=z32, eq=sz)
    pick('ZV', {'0': k0, '1': k1, 'NNFLAG': c.NOT(nflag), 'XZ': 'XZ',
                'ZV5A': c.AND(sflag, sz)}, out='ZV')
    pick('NV', {'0': k0, '1': k1, 'ESGN': esgn}, out='NV')
    pick('ZSEL', {'BM': 'BM', 'ONES': ones, 'FM': 'FM', 'FSEL': fsel}, 32, out='ZSEL')
    return c


# ------------------------------------------------------------------ other blocks
def instr_decode(p):
    c = p.circuit('am29332_instr_decode', 'instr_decode')
    c.input('I', 9)
    c.output('OP', 7), c.output('BWC', 2), c.output('BM', 32), c.output('MSB', 5)
    c.output('P_REG'), c.output('W_REG')
    op, bwc = c.bits('I', 9, [(0, 6), (7, 8)])
    c.add('Buffer', [('width', 7)], out='OP', **{'in': op})
    c.add('Buffer', [('width', 2)], out='BWC', **{'in': bwc})
    c.mux(bwc, [c.const(v, 32) for v in (ONES, 0xFF, 0xFFFF, 0xFFFFFF)], out='BM', width=32)
    c.mux(bwc, [c.const(v, 5) for v in (31, 7, 15, 23)], out='MSB', width=5)
    i7, i8 = c.split(bwc, 2)
    c.add('Buffer', out='P_REG', **{'in': i8})
    c.add('Buffer', out='W_REG', **{'in': i7})
    return c


def byte_parity(c, net):
    d = c.split(net, 32)
    return [c.XOR(*d[8 * k:8 * k + 8]) for k in range(4)]


def parity_checker(p):
    c = p.circuit('am29332_parity_checker', 'parity_checker')
    c.input('DA', 32), c.input('PA', 4), c.input('DB', 32), c.input('PB', 4), c.output('PERR')
    pa, pb = c.split('PA', 4), c.split('PB', 4)
    errs = [c.XOR(x, y) for x, y in zip(byte_parity(c, 'DA'), pa)] + \
        [c.XOR(x, y) for x, y in zip(byte_parity(c, 'DB'), pb)]
    c.OR(*errs, out='PERR')
    return c


def parity_gen(p):
    c = p.circuit('am29332_parity_gen', 'parity_gen')
    c.input('Y', 32), c.output('PY', 4)
    c.join(byte_parity(c, 'Y'), [1] * 4, out='PY')
    return c


def macro_mux(p):
    c = p.circuit('am29332_macro_mux', 'macro_mux')
    for n in ('MM', 'MCIN', 'MLINK', 'C', 'L'):
        c.input(n)
    c.output('CIN'), c.output('LIN')
    c.mux('MM', ['C', 'MCIN'], out='CIN')
    c.mux('MM', ['L', 'MLINK'], out='LIN')
    return c


def reg_mux(p, name, w):
    c = p.circuit('am29332_%s_mux' % name, '%s_mux' % name)
    a, b, o = {'width': ('W', 'WR', 'WIDTH'), 'pos': ('P', 'PR', 'POS')}[name]
    c.input('SEL_REG'), c.input(a, w), c.input(b, w), c.output(o, w)
    c.mux('SEL_REG', [a, b], out=o, width=w)
    return c


def mask_generator(p):
    c = p.circuit('am29332_mask_generator', 'mask_generator')
    c.input('POS', 5), c.input('WIDTH', 5), c.output('FM', 32), c.output('FM0', 32)
    c.rom('WIDTH', 'FM0', 5, 32, [ONES] + [(1 << w) - 1 for w in range(1, 32)], label='ONES')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out='FM', dist='POS', **{'in': 'FM0'})
    return c


def funnel_ctrl(op, neg):
    """(hi, lo, use_b, sign_fill) of the RTL funnel shifter."""
    use_b = int(op in (0x61, 0x63, 0x65, 0x7B))
    if op in (0x64, 0x65):
        return 'X', 'X', use_b, 0
    if op in (0x7C, 0x7D):
        ab = ('B', 'A') if op == 0x7C else ('A', 'B')
        return (ab if not neg else ab[::-1]) + (use_b, 0)
    if 0x60 <= op <= 0x63:
        return ('X', 'Z', use_b, 0) if not neg else ('FILL', 'X', use_b, int(op <= 0x61))
    return ('X', 'Z', use_b, 0) if not neg else ('X', 'X', use_b, 0)


def funnel_shifter(p):
    c = p.circuit('am29332_funnel_shifter', 'funnel_shifter')
    c.input('OP', 7), c.input('A', 32), c.input('B', 32), c.input('POS', 6), c.output('F', 32)
    his, los = ['X', 'FILL', 'A', 'B'], ['X', 'Z', 'A', 'B']

    def word(a):
        hi, lo, ub, sf = funnel_ctrl(a & 0x7F, a >> 7)
        return his.index(hi) | los.index(lo) << 2 | ub << 4 | sf << 5
    pos40, pos5 = c.bits('POS', 6, [(0, 4), (5, 5)])
    c.rom(c.join(['OP', pos5], [7, 1]), 'ctl', 8, 6, [word(a) for a in range(256)],
          label='FUNNEL')
    hs, ls, ub, sf = c.bits('ctl', 6, [(0, 1), (2, 3), (4, 4), (5, 5)])
    x = c.mux(ub, ['A', 'B'], width=32)
    fill = c.AND(sf, c.bits(x, 32, [(31, 31)])[0])
    hi = c.mux(hs, [x, c.join([fill] * 32, [1] * 32), 'A', 'B'], width=32)
    lo = c.mux(ls, [x, c.const(0, 32), 'A', 'B'], width=32)
    # top word of {hi, lo} << n = (hi << n) | ((lo >> 1) >> (31 - n))
    up, dn = c.tmp('up'), c.tmp('dn')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=up, dist=pos40, **{'in': hi})
    lo1 = c.join([c.bits(lo, 32, [(1, 31)])[0], c.const(0)], [31, 1])
    c.add('Shifter', [('width', 32), ('shift', 'lr')], out=dn, dist=c.NOT(pos40, width=5),
          **{'in': lo1})
    c.OR(up, dn, out='F', width=32)
    return c


def updown_shifter(p):
    c = p.circuit('am29332_updown_shifter', 'updown_shifter')
    c.input('R', 34), c.input('YM', 2), c.input('YF'), c.input('YFULL'), c.input('US', 3)
    c.input('BM', 32), c.input('MSB', 5)
    for n in ('A', 'B', 'Q', 'STR'):
        c.input(n, 32)
    c.output('Y', 32)
    r32, r30, r33_2 = c.bits('R', 34, [(0, 31), (0, 30), (2, 33)])
    yfm = c.tmp('yfm')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=yfm, dist='MSB',
          **{'in': c.join(['YF', c.const(0, 31)], [1, 31])})
    rm = c.AND(r32, 'BM', width=32)
    sh1 = c.OR(c.join([c.bits(rm, 32, [(1, 31)])[0], c.const(0)], [31, 1]), yfm, width=32)
    up = c.join(['YF', r30], [1, 31])
    sh2 = c.mux('YFULL', [c.AND(up, 'BM', width=32), up], width=32)
    sh3 = c.AND(r33_2, 'BM', width=32)
    sh = c.mux('YM', [r32, sh1, sh2, sh3], out='sh', width=32)
    shm = c.mux(c.bits('MSB', 5, [(3, 4)])[0], c.bits(sh, 32, [(b, b) for b in (7, 15, 23, 31)]))
    z = c.const(0, 32)
    un = c.mux('US', ['B', 'A', 'Q', 'STR', z, c.join([shm] * 32, [1] * 32), z, z], width=32)
    merged = c.OR(c.AND(sh, 'BM', width=32), c.AND(un, c.NOT('BM', width=32), width=32),
                  width=32)
    c.add('Comparator', [('width', 3), ('mode', 'unsigned')], a='US', b=c.const(6, 3), eq='u6')
    c.mux('u6', [merged, sh], out='Y', width=32)
    return c


def q_shifter(p):
    c = p.circuit('am29332_q_shifter', 'q_shifter')
    c.input('QM', 3), c.input('QF', 2), c.input('R', 32), c.input('Q', 32), c.input('BM', 32)
    c.input('MSB', 5), c.output('QN', 32)
    qf0 = c.bits('QF', 2, [(0, 0)])[0]
    qm = c.AND('Q', 'BM', width=32)
    m1, m2 = c.tmp('m1'), c.tmp('m2')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=m1, dist='MSB',
          **{'in': c.join([qf0, c.const(0, 31)], [1, 31])})
    msb1 = c.tmp('msb1')
    c.add('Subtractor', [('width', 5)], a='MSB', b=c.const(1, 5), out=msb1)
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=m2, dist=msb1,
          **{'in': c.join(['QF', c.const(0, 30)], [2, 30])})
    s2 = c.OR(c.join([c.bits(qm, 32, [(1, 31)])[0], c.const(0)], [31, 1]), m1, width=32)
    s3 = c.join([qf0, c.bits('Q', 32, [(0, 30)])[0]], [1, 31])
    s4 = c.OR(c.join([c.bits(qm, 32, [(2, 31)])[0], c.const(0, 2)], [30, 2]), m2, width=32)
    s = c.mux('QM', ['Q', 'R', s2, s3, s4, 'Q', 'Q', 'Q'], width=32)
    merged = c.OR(c.AND(s, 'BM', width=32), c.AND('Q', c.NOT('BM', width=32), width=32),
                  width=32)
    c.add('Comparator', [('width', 3), ('mode', 'unsigned')], a='QM', b=c.const(5, 3), eq='q5')
    c.mux('q5', [merged, c.join([qf0, c.bits('Q', 32, [(1, 31)])[0]], [1, 31])], out='QN',
          width=32)
    return c


def q_register(p):
    c = p.circuit('am29332_q_register', 'q_register')
    c.input('CP'), c.input('HOLD'), c.input('D', 32), c.output('Q', 32)
    c.add('Register', [('width', 32)], label='Q', q='Q', d='D', clk='CP', en=c.NOT('HOLD'))
    return c


def view(c, s, bor, out=None):
    """The status word as read: bits 13-15 computed, 23 LOW."""
    lo, b16, b17, b18, b19, mid, hi = c.bits(s, 32, [(0, 12), (16, 16), (17, 17), (18, 18),
                                                     (19, 19), (16, 22), (24, 31)])
    b13 = c.OR(c.mux(bor, [c.NOT(b16), b16]), b19)
    b14 = c.XOR(b17, b18)
    return c.join([lo, b13, b14, c.OR(b14, b19), mid, c.const(0), hi],
                  [13, 1, 1, 1, 7, 1, 8], out=out)


def status_register(p):
    c = p.circuit('am29332_status_register', 'status_register')
    c.input('CP'), c.input('HOLD'), c.input('BOROW'), c.input('D', 32)
    c.output('ST', 32), c.output('STR', 32)
    c.add('Register', [('width', 32)], label='ST', q='ST', d='D', clk='CP', en=c.NOT('HOLD'))
    view(c, 'ST', 'BOROW', out='STR')
    return c


def status_next(p):
    c = p.circuit('am29332_status_next', 'status_next')
    for n in ('ST', 'Y', 'R', 'BM'):
        c.input(n, 32)
    c.input('MSB', 5), c.input('LDST'), c.input('PRE'), c.input('PRV', 5), c.input('STB', 2)
    c.input('BITPOS', 5), c.input('FE', 7)
    for n in ('FC', 'FV', 'FL', 'FMF', 'FS', 'ZM', 'ZV'):
        c.input(n)
    c.input('ZSEL', 32), c.input('NM', 2), c.input('NV'), c.input('NCE'), c.input('NCV', 8)
    c.output('SN', 32)
    yz = c.tmp('yz')
    c.add('Comparator', [('width', 32), ('mode', 'unsigned')], a=c.AND('Y', 'ZSEL', width=32),
          b=c.const(0, 32), eq=yz)
    zf = c.mux('ZM', [yz, 'ZV'])
    ymsb = c.mux(c.bits('MSB', 5, [(3, 4)])[0], c.bits('Y', 32, [(b, b) for b in (7, 15, 23, 31)]))
    nf = c.mux('NM', [ymsb, c.bits('Y', 32, [(31, 31)])[0], 'NV', 'NV'])
    st_hi = c.bits('ST', 32, [(8, 31)])[0]
    w1 = c.mux('PRE', ['ST', c.join(['PRV', c.const(0, 3), st_hi], [5, 3, 24])], width=32)
    m = c.tmp('m')
    c.add('Shifter', [('width', 32), ('shift', 'll')], out=m, dist='BITPOS',
          **{'in': c.const(1, 32)})
    w2 = c.mux('STB', [w1, c.OR(w1, m, width=32), c.AND(w1, c.NOT(m, width=32), width=32), w1],
               width=32)
    b = c.split(w2, 32)
    fe = c.split('FE', 7)
    for k, v in enumerate(['FC', nf, 'FV', zf, 'FL', 'FMF', 'FS']):
        b[16 + k] = c.mux(fe[k], [b[16 + k], v])
    hi = c.mux('NCE', [c.join(b[24:32], [1] * 8), 'NCV'], width=8)
    w3 = c.join(b[:24] + [hi], [1] * 24 + [8])
    ld = c.OR(c.AND('R', 'BM', width=32), c.AND('ST', c.NOT('BM', width=32), width=32),
              width=32)
    c.AND(c.mux('LDST', [w3, ld], width=32), c.const(ONES ^ 0x0080E000, 32), out='SN',
          width=32)
    return c


def status_mux(p):
    c = p.circuit('am29332_status_mux', 'status_mux')
    c.input('RS'), c.input('HOLD'), c.input('FE', 5), c.input('ST', 5), c.input('SN', 5)
    c.output('FLAGS', 5)
    # ST/SN are bits 20..16 of the status words (C N V Z L); the pins, low
    # bit first, are C Z N V L.
    order = [0, 3, 1, 2, 4]

    def pins(n):
        x = c.split(n, 5)
        return c.join([x[k] for k in order], [1] * 5)
    fe = c.split('FE', 5)
    aff = c.join([fe[k] for k in order], [1] * 5)
    reg_f, alu_f = pins('ST'), pins('SN')
    mixed = c.OR(c.AND(alu_f, aff, width=5), c.AND(reg_f, c.NOT(aff, width=5), width=5), width=5)
    c.mux(c.NOR('RS', 'HOLD'), [reg_f, mixed], out='FLAGS', width=5)
    return c


def ms_comparator(p):
    c = p.circuit('am29332_ms_comparator', 'ms_comparator')
    c.input('OEY_n')
    for n, w in (('Y', 32), ('PY', 4), ('ST', 5), ('PERR', 1)):
        c.input(n + '_pre', w), c.input(n + '_pin', w)
        c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=n + '_pre', b=n + '_pin',
              eq=n + '_eq')
    c.output('MSERR')
    c.expr('~OEY_n & ~(Y_eq & PY_eq) | ~ST_eq | ~PERR_eq', out='MSERR')
    return c


PINS_IN = [('CP', 1), ('I', 9), ('DA', 32), ('DB', 32), ('PA', 4), ('PB', 4), ('P', 6),
           ('W', 5), ('BOROW', 1), ('MCIN', 1), ('MLINK', 1), ('MM', 1), ('RS', 1), ('HOLD', 1),
           ('OEY_n', 1), ('SLAVE', 1), ('Y_in', 32), ('PY_in', 4), ('FLAGS_in', 5),
           ('PERR_in', 1)]
PINS_OUT = [('Y_out', 32), ('Y_oe', 1), ('PY_out', 4), ('FLAGS_out', 5), ('FLAGS_oe', 1),
            ('PERR_out', 1), ('PERR_oe', 1), ('MSERR', 1)]


def build():
    p = circ.Project('am29332')
    t = p.circuit('am29332', 'Am29332')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(instr_decode(p), I='I', OP='op', BWC='bwc', BM='bm', MSB='msb', P_REG='p_reg',
          W_REG='w_reg')
    t.sub(parity_checker(p), DA='DA', PA='PA', DB='DB', PB='PB', PERR='PERR_out')
    st16, st20, st12_8, st5_0, st20_16 = t.bits('st', 32, [(16, 16), (20, 20), (8, 12), (0, 5),
                                                           (16, 20)])
    t.sub(macro_mux(p), MM='MM', MCIN='MCIN', MLINK='MLINK', C=st16, L=st20, CIN='cin',
          LIN='lin')
    t.sub(reg_mux(p, 'width', 5), SEL_REG='w_reg', W='W', WR=st12_8, WIDTH='width')
    t.sub(reg_mux(p, 'pos', 6), SEL_REG='p_reg', P='P', PR=st5_0, POS='pos')
    pos40 = t.bits('pos', 6, [(0, 4)])[0]
    t.sub(mask_generator(p), POS=pos40, WIDTH='width', FM='fm', FM0='fm0')
    t.sub(funnel_shifter(p), OP='op', A='DA', B='DB', POS='pos', F='fun')
    t.sub(alu(p), OP='op', BWC='bwc', BM='bm', MSB='msb', A='DA', B='DB', Q='q', STR='str',
          CIN='cin', LIN='lin', BOROW='BOROW', POS='pos', FUN='fun', FM='fm', FM0='fm0', R='r',
          YM='ym', YF='yf', YFULL='yfull', US='us', QM='qm', QF='qf', FE='fe', FC='fc',
          FV='fv', FL='fl', FMF='fmf', FS='fs', ZM='zm', ZV='zv', ZSEL='zsel', NM='nm',
          NV='nv', NCE='nce', NCV='ncv', PRE='pre', PRV='prv', LDST='ldst', STB='stb')
    t.sub(updown_shifter(p), R='r', YM='ym', YF='yf', YFULL='yfull', US='us', BM='bm',
          MSB='msb', A='DA', B='DB', Q='q', STR='str', Y='y_sh')
    r32 = t.bits('r', 34, [(0, 31)])[0]
    t.sub(status_next(p), ST='st', Y='y_sh', R=r32, BM='bm', MSB='msb', LDST='ldst', PRE='pre',
          PRV='prv', STB='stb', BITPOS=pos40, FE='fe', FC='fc', FV='fv', FL='fl', FMF='fmf',
          FS='fs', ZM='zm', ZV='zv', ZSEL='zsel', NM='nm', NV='nv', NCE='nce', NCV='ncv',
          SN='sn')
    t.sub(status_register(p), CP='CP', HOLD='HOLD', BOROW='BOROW', D='sn', ST='st', STR='str')
    snr = view(t, 'sn', 'BOROW')
    stb0, stb1 = t.split('stb', 2)
    t.mux(t.OR(stb0, stb1), ['y_sh', snr], out='Y_out', width=32)
    t.sub(q_shifter(p), QM='qm', QF='qf', R=r32, Q='q', BM='bm', MSB='msb', QN='qn')
    t.sub(q_register(p), CP='CP', HOLD='HOLD', D='qn', Q='q')
    t.sub(status_mux(p), RS='RS', HOLD='HOLD', FE=t.bits('fe', 7, [(0, 4)])[0],
          ST=st20_16, SN=t.bits('sn', 32, [(16, 20)])[0], FLAGS='FLAGS_out')
    t.sub(parity_gen(p), Y='Y_out', PY='PY_out')
    t.expr('~OEY_n & ~SLAVE', out='Y_oe')
    t.NOT('SLAVE', out='FLAGS_oe')
    t.NOT('SLAVE', out='PERR_oe')
    t.sub(ms_comparator(p), OEY_n='OEY_n', Y_pre='Y_out', Y_pin='Y_in', PY_pre='PY_out',
          PY_pin='PY_in', ST_pre='FLAGS_out', ST_pin='FLAGS_in', PERR_pre='PERR_out',
          PERR_pin='PERR_in', MSERR='MSERR')
    return p


OUTMAP = dict(Y='Y_out', Y_oe='Y_oe', PY='PY_out', ST='FLAGS_out', ST_oe='FLAGS_oe',
              PERR='PERR_out', PERR_oe='PERR_oe', MSERR='MSERR')
# pin -> (model output, its enable, FORCE bit, another device's value)
BUS = dict(Y_in=('Y', 'Y_oe', 0, 'Y_x'), PY_in=('PY', 'Y_oe', 1, 'PY_x'),
           FLAGS_in=('ST', 'ST_oe', 2, 'ST_x'), PERR_in=('PERR', 'PERR_oe', 3, 'PERR_x'))


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    chip = model.Alu()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    plain = ['I', 'DA', 'DB', 'PA', 'PB', 'P', 'W', 'BOROW', 'MCIN', 'MLINK', 'MM', 'RS', 'HOLD',
             'OEY_n', 'SLAVE']
    for line in buf.getvalue().split('\n'):
        if not line.strip():
            continue
        s = {k: int(x, 16) for k, x in zip(model.FIELDS, line.split())}
        chip.slave = bool(s['SLAVE'])
        out = chip.step(s)
        ins = {k: s[k] for k in plain}
        for pin, (own, oe, bit, ext) in BUS.items():
            ins[pin] = out[own] if out[oe] and not (s['FORCE'] >> bit) & 1 else s[ext]
        v.row(dict(ins, CP=0, **{OUTMAP[k]: x for k, x in out.items()}))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29332.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
