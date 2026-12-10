#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29C660, block level
(logisim/am29c660.circ).

One subcircuit per RTL module (rtl/am29c660_<unit>.v). The check-bit codes
are read from rtl/am29c660_codes.vh: each check bit is an XOR gate over the
data bits of its code row, and the bit-in-error decode and the error
detector compare the syndrome with each data bit's code column, as the
RTL's generate loops do. The latches are registers with a high-level trigger
and an asynchronous clear. ../../Am29C660_CLK/tools/am29c660_clk_logisim.py
reuses these blocks.

The chip has no clock. Each model line (tools/am29c660_model.py gen) is
applied in the testbench's steps (tb/tb_am29c660.v): close the latches the
line closes, change DATA and CB, change the controls, open the line's latch
enables (outputs checked). The control change is split so that every state
on the way acts like the old line or the new one (CODE ID first when moving
to Internal Control, last when leaving it): the model, like the testbench,
knows only those two, and Initialize clears the Data Input Latch at once.

Usage: LOGISIM_JAR=... am29c660_logisim.py [--no-test] [LINES [SEED]]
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
import am29c660_model as model  # noqa: E402

PINS_IN = [('DATA_in', 32), ('CB', 8), ('LE_IN', 1), ('LE_OUT_GENERATE', 1), ('LE_DIAG', 1),
           ('CODE_ID', 2), ('DIAG_MODE', 2), ('CORRECT', 1), ('OE_BYTE_n', 4), ('OE_SC_n', 1)]
PINS_OUT = [('DATA_out', 32), ('DATA_oe', 4), ('SC', 8), ('SC_oe', 1), ('ERROR_n', 1),
            ('MULT_n', 1)]
ROWS = ('CX', 'C0', 'C1', 'C2', 'C4', 'C8', 'C16', 'C32')        # check bit 0 .. 7


def codes():
    """{'M32': [mask per check bit], 'M64L': [...], 'M64H': [...]} from the .vh."""
    text = open(os.path.join(HERE, '..', 'rtl', 'am29c660_codes.vh')).read()
    m = dict(re.findall(r"(M\w+_C\w+)\s*=\s*32'h([0-9a-fA-F]+)", text))
    return {k: [int(m['%s_%s' % (k, r)], 16) for r in ROWS if '%s_%s' % (k, r) in m]
            for k in ('M32', 'M64L', 'M64H')}


CODES = codes()


def column(code, i):
    """Data bit i's code column: check bit k of the column is bit i of row k."""
    return sum(((mask >> i) & 1) << k for k, mask in enumerate(CODES[code]))


def eq(c, a, k, w, out=None):
    out = out or c.tmp('eq')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=c.const(k, w), eq=out)
    return out


def control_logic(p):
    c = p.circuit('am29c660_control_logic', 'control_logic')
    c.input('CODE_ID', 2), c.input('DIAG_MODE', 2), c.input('CORRECT'), c.input('GENERATE_n')
    c.input('DL_CTRL', 5)
    c.output('ID', 2)
    for n in ('GEN', 'DGEN', 'DET', 'USE_DL', 'PASS', 'INIT', 'CORR'):
        c.output(n)
    eq(c, 'CODE_ID', 1, 2, out='INTERNAL')
    dl_cid, dl_dm, dl_c = c.bits('DL_CTRL', 5, [(0, 1), (2, 3), (4, 4)])
    c.mux('INTERNAL', ['CODE_ID', dl_cid], out='CID', width=2)
    c.mux('INTERNAL', ['DIAG_MODE', dl_dm], out='DM', width=2)
    c.mux('INTERNAL', ['CORRECT', dl_c], out='C_EN')
    c.mux(eq(c, 'CID', 1, 2), ['CID', c.const(0, 2)], out='ID', width=2)   # 01: as 00
    dm0, dm1 = c.split('DM', 2)
    # INIT = DM 11 and C_EN: each input through one gate, so simultaneous
    # changes reach the AND together (no transient Initialize).
    c.AND(c.add_buf(dm0), c.add_buf(dm1), c.add_buf('C_EN'), out='INIT')
    eq(c, 'DM', 3, 2, out='DM3')
    eq(c, 'DM', 1, 2, out='DM1')
    eq(c, 'DM', 2, 2, out='DM2')
    c.expr('DM3 & ~C_EN', out='PASS')
    c.expr('DM1 & ~GENERATE_n', out='DGEN')
    c.expr('~DM3 & ~DM1 & ~GENERATE_n | INIT', out='GEN')
    c.expr('~DM3 & GENERATE_n', out='DET')
    c.expr('DGEN | DET & DM2', out='USE_DL')
    c.expr('DET & C_EN', out='CORR')
    return c


def check_bit_gen(p):
    c = p.circuit('am29c660_check_bit_gen', 'check_bit_gen')
    c.input('D', 32), c.input('ID', 2), c.output('G', 8)
    d = c.split('D', 32)
    parity = {}

    def par(mask):
        if mask not in parity:
            parity[mask] = c.XOR(*[d[i] for i in range(32) if mask >> i & 1],
                                 out='P%08X' % mask)
        return parity[mask]
    g32 = c.join([par(m) for m in CODES['M32']], [1] * 7)
    gl = c.join([par(m) for m in CODES['M64L']], [1] * 8)
    gh = c.join([par(m) for m in CODES['M64H']], [1] * 8)
    odd = c.const(0x0C, 8)                                  # C1, C2: odd parity
    r32 = c.join([c.XOR(g32, c.const(0x0C, 7), width=7), c.const(0)], [7, 1])
    c.mux('ID', [r32, r32, gl, c.XOR(gh, odd, width=8)], out='G', width=8)
    return c


def check_mux(p):
    c = p.circuit('am29c660_check_mux', 'check_mux')
    c.input('CL', 8), c.input('DL', 8), c.input('USE_DL'), c.input('ID', 2), c.output('M', 8)
    c.mux(c.expr('USE_DL & ~%s' % eq(c, 'ID', 3, 2)), ['CL', 'DL'], out='M', width=8)
    return c


def syndrome_gen(p):
    c = p.circuit('am29c660_syndrome_gen', 'syndrome_gen')
    c.input('G', 8), c.input('M', 8), c.input('GEN'), c.input('ID', 2), c.output('S', 8)
    sel = c.expr('GEN & ~%s' % eq(c, 'ID', 3, 2))
    c.mux(sel, [c.XOR('G', 'M', width=8), 'G'], out='S', width=8)
    return c


def output_mux(p):
    c = p.circuit('am29c660_output_mux', 'output_mux')
    c.input('S', 8), c.input('CL', 8), c.input('DL', 8), c.input('PASS'), c.input('DGEN')
    c.input('ID', 2), c.output('SC', 8)
    v = c.mux('DGEN', ['S', 'DL'], width=8)
    v = c.mux(c.expr('PASS | DGEN & %s' % eq(c, 'ID', 3, 2)), [v, 'CL'], out='V', width=8)
    lo, hi = c.bits(v, 8, [(0, 6), (7, 7)])
    c.join([lo, c.OR(hi, eq(c, 'ID', 0, 2))], [7, 1], out='SC')
    return c


def error_detect(p):
    c = p.circuit('am29c660_error_detect', 'error_detect')
    c.input('S', 8), c.input('ID', 2), c.input('DET'), c.output('ERROR_n'), c.output('MULT_n')
    id0 = eq(c, 'ID', 0, 2)
    s_lo = c.bits('S', 8, [(0, 6)])[0]
    c.mux(id0, ['S', c.join([s_lo, c.const(0)], [7, 1])], out='SM', width=8)
    hits = {k: [eq(c, 'SM', column(k, i), 8) for i in range(32)] for k in CODES}
    any32, anyl, anyh = (c.OR(*hits[k]) for k in ('M32', 'M64L', 'M64H'))
    c.mux(id0, [c.OR(anyl, anyh), any32], out='DATA_BIT')
    sm1 = c.tmp('sm1')
    c.add('Subtractor', [('width', 8)], a='SM', b=c.const(1, 8), out=sm1)
    nz = c.NOT(eq(c, 'SM', 0, 8), out='NZ')
    c.AND(nz, eq(c, c.AND('SM', sm1, width=8), 0, 8), out='CHECK_BIT')   # one bit set
    c.expr('~(DET & NZ)', out='ERROR_n')
    c.expr('~(DET & NZ & ~DATA_BIT & ~CHECK_BIT)', out='MULT_n')
    return c


def decode_mux(p):
    c = p.circuit('am29c660_decode_mux', 'decode_mux')
    c.input('S', 8), c.input('CB', 8), c.input('ID', 2), c.output('X', 8)
    c.mux(eq(c, 'ID', 2, 2), ['S', 'CB'], out='X', width=8)
    return c


def bit_in_error_decode(p):
    c = p.circuit('am29c660_bit_in_error_decode', 'bit_in_error_decode')
    c.input('X', 8), c.input('ID', 2), c.output('FLIP', 32)
    x7 = c.bits('X', 8, [(0, 6)])[0]
    flips = []
    for i in range(32):
        c32 = eq(c, x7, column('M32', i), 7)
        cl = eq(c, 'X', column('M64L', i), 8)
        ch = eq(c, 'X', column('M64H', i), 8)
        flips.append(c.mux('ID', [c32, c32, cl, ch], out='F%d' % i))
    c.join(flips, [1] * 32, out='FLIP')
    return c


def correction_logic(p):
    c = p.circuit('am29c660_correction_logic', 'correction_logic')
    c.input('D', 32), c.input('FLIP', 32), c.input('CORR'), c.output('DOL_IN', 32)
    c.mux('CORR', ['D', c.XOR('D', 'FLIP', width=32)], out='DOL_IN', width=32)
    return c


def core(p):
    c = p.circuit('am29c660_core', 'core')
    for n, w in (('dil', 32), ('cl', 8), ('dl', 32), ('CB', 8), ('CODE_ID', 2), ('DIAG_MODE', 2),
                 ('CORRECT', 1), ('GENERATE_n', 1)):
        c.input(n, w)
    for n, w in (('SC', 8), ('ERROR_n', 1), ('MULT_n', 1), ('dol_in', 32), ('init', 1)):
        c.output(n, w)
    dl_lo, dl_ctrl = c.bits('dl', 32, [(0, 7), (8, 12)])
    c.sub(control_logic(p), CODE_ID='CODE_ID', DIAG_MODE='DIAG_MODE', CORRECT='CORRECT',
          GENERATE_n='GENERATE_n', DL_CTRL=dl_ctrl, ID='id', GEN='gen', DGEN='dgen', DET='det',
          USE_DL='use_dl', PASS='pass', INIT='init', CORR='corr')
    c.sub(check_bit_gen(p), D='dil', ID='id', G='g')
    c.sub(check_mux(p), CL='cl', DL=dl_lo, USE_DL='use_dl', ID='id', M='m')
    c.sub(syndrome_gen(p), G='g', M='m', GEN='gen', ID='id', S='s')
    c.sub(output_mux(p), S='s', CL='cl', DL=dl_lo, PASS='pass', DGEN='dgen', ID='id', SC='SC')
    c.sub(error_detect(p), S='s', ID='id', DET='det', ERROR_n='ERROR_n', MULT_n='MULT_n')
    c.sub(decode_mux(p), S='s', CB='CB', ID='id', X='x')
    c.sub(bit_in_error_decode(p), X='x', ID='id', FLIP='flip')
    c.sub(correction_logic(p), D='dil', FLIP='flip', CORR='corr', DOL_IN='dol_in')
    return c


def latch(p, w, clocked):
    name = 'am29c660_%slatch%d' % ('clk_' if clocked else '', w)
    c = p.circuit(name, 'latch %d' % w)
    if clocked:
        c.input('CLK')
    c.input('LE'), c.input('CLR'), c.input('D', w), c.output('Q', w)
    if clocked:
        # Q = CLR ? 0 : LE ? D : R; R loads Q on each CLK rise
        c.add('Register', [('width', w)], label='R', q='R', d='Q', clk='CLK')
        c.mux('CLR', [c.mux('LE', ['R', 'D'], width=w), c.const(0, w)], out='Q', width=w)
    else:
        c.add('Register', [('width', w), ('trigger', 'high')], label='L', q='Q', d='D',
              clk='LE', clr='CLR')
    return c


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    if clocked:
        t.input('CLK')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    clk = {'CLK': 'CLK'} if clocked else {}
    l32, zero = latch(p, 32, clocked), t.const(0)
    t.sub(l32, LE='LE_IN', CLR='init', D='DATA_in', Q='dil', **clk)
    t.sub(latch(p, 8, clocked), LE='LE_IN', CLR=zero, D='CB', Q='cl', **clk)
    t.sub(l32, LE='LE_DIAG', CLR=zero, D='DATA_in', Q='dl', **clk)
    t.sub(l32, LE='LE_OUT_GENERATE', CLR=zero, D='dol_in', Q='DATA_out', **clk)
    t.sub(core(p), dil='dil', cl='cl', dl='dl', CB='CB', CODE_ID='CODE_ID',
          DIAG_MODE='DIAG_MODE', CORRECT='CORRECT', GENERATE_n='LE_OUT_GENERATE', SC='SC',
          ERROR_n='ERROR_n', MULT_n='MULT_n', dol_in='dol_in', init='init')
    t.NOT('OE_BYTE_n', out='DATA_oe', width=4)
    t.NOT('OE_SC_n', out='SC_oe')
    return t


def build():
    p = circ.Project('am29c660')
    top(p, 'am29c660', 'Am29C660', False)
    return p


def stimulus(lines, seed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen1(lines, seed)
    for line in buf.getvalue().split('\n')[:-1]:
        yield dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))


def pins(s):
    """Model fields -> pin names."""
    return dict(DATA_in=s['DATA'], CB=s['CB'], LE_IN=s['LE_IN'], LE_OUT_GENERATE=s['LE_OUT'],
                LE_DIAG=s['LE_DIAG'], CODE_ID=s['CODE_ID'], DIAG_MODE=s['DIAG_MODE'],
                CORRECT=s['CORRECT'], OE_BYTE_n=s['OE_BYTE_n'], OE_SC_n=s['OE_SC_n'])


def steps(prev, s):
    """The testbench's steps from line prev to line s (pin dicts), before the
    final one (all of s)."""
    cur = dict(prev)
    for le in ('LE_IN', 'LE_OUT_GENERATE', 'LE_DIAG'):          # (1) close
        if not s[le]:
            cur[le] = 0
    yield dict(cur)
    cur.update(DATA_in=s['DATA_in'], CB=s['CB'])                # (2a) data
    yield dict(cur)
    # (2b) controls: CODE ID first into Internal Control, last out of it
    order = (['CODE_ID'], ['DIAG_MODE', 'CORRECT', 'OE_BYTE_n', 'OE_SC_n'])
    if s['CODE_ID'] != 1:
        order = order[::-1]
    for group in order:
        cur.update({k: s[k] for k in group})
        yield dict(cur)


def expected(o):
    return {n: o[n] for n, _ in PINS_OUT}


def vectors(lines=3000, seed=1):
    chip = model.Slice()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = pins(dict(DATA=0, CB=0, LE_IN=0, LE_OUT=0, LE_DIAG=0, CODE_ID=0, DIAG_MODE=0,
                     CORRECT=0, OE_BYTE_n=0, OE_SC_n=0))
    for s in stimulus(lines, seed):
        new = pins(s)
        for row in steps(prev, new):
            v.row(row)
        v.row(dict(new, **expected(chip.step(s))))
        prev = new
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29c660.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
