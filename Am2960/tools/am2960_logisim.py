#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2960, block level (logisim/am2960.circ).

One subcircuit per RTL module (rtl/am2960_<unit>.v). The parity trees,
multiplexers and gates are built from components; the RTL's case tables
(the triple/multiple-error row lookup, the bit-in-error decode and the
byte select) are ROMs whose contents are generated here from those tables.
The latches are registers with a high-level trigger and an asynchronous
clear. ../../Am2960_CLK/tools/am2960_clk_logisim.py reuses these blocks.

The chip has no clock. Each model line (tools/am2960_model.py gen) becomes
three vector rows, as in tb/tb_am2960.v: latch enables off, the new inputs,
then the latch enables (outputs checked). Between the first two, the control
inputs pass through a safe state (PASS THRU HIGH, DIAG MODE 00, then the new
CODE ID): Initialize (DIAG MODE 11 without PASS THRU) clears the Data Input
Latch asynchronously, and Logisim's gate delays would otherwise show it for
a moment when PASS THRU and DIAG MODE change together, or when control moves
between the pins and the Diagnostic Latch (a hazard of the real part too;
the RTL testbench changes inputs atomically). DATA_out is checked only where the
model defines it.

Usage: LOGISIM_JAR=... am2960_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2960_model as model  # noqa: E402

PINS_IN = [('DATA_in', 16), ('CB', 7), ('LE_IN', 1), ('LE_OUT', 1), ('LE_DIAG', 1),
           ('GENERATE_n', 1), ('CORRECT', 1), ('PASS_THRU', 1), ('DIAG_MODE', 2),
           ('CODE_ID', 3), ('OE_BYTE0_n', 1), ('OE_BYTE1_n', 1), ('OE_SC_n', 1)]
PINS_OUT = [('DATA_out', 16), ('DATA_oe0', 1), ('DATA_oe1', 1), ('SC', 7), ('SC_oe', 1),
            ('ERROR_n', 1), ('MULT_n', 1)]
FIELDS = [n for n, _ in PINS_IN]


def bit(x, n):
    return (x >> n) & 1


# ----------------------------------------------------------- ROM contents
TOME_ROWS = [0b0000_1110_1110_1000, 0b1111_0000_0000_1110, 0b0000_0000_0000_1110,
             0b1111_0000_0000_1111, 0b1111_0000_0000_1110, 0b1111_0000_0000_0000,
             0b1111_0000_0000_1111, 0b1111_1111_1111_0000]


def tome_table():
    """rtl/am2960_error_detect.v: address ts[6:0] -> tome."""
    t = []
    for ts in range(128):
        row = TOME_ROWS[bit(ts, 1) << 2 | bit(ts, 2) << 1 | bit(ts, 3)]
        col = bit(ts, 4) << 3 | bit(ts, 5) << 2 | bit(ts, 6) << 1 | bit(ts, 0)
        t.append(bit(row, col))
    return t


LO_BIT = {0b0011: 5, 0b0101: 1, 0b0110: 2, 0b0111: 6, 0b1010: 3, 0b1011: 7, 0b1101: 0,
          0b1110: 4}
HI_BIT = {0b0001: 3, 0b0010: 6, 0b0100: 0, 0b0101: 4, 0b1000: 1, 0b1001: 5, 0b1010: 7,
          0b1100: 2}


def bitdec_table():
    """rtl/am2960_error_correct.v: address {cs2, cs1, cs4, cs3} -> {hi_bit, lo_bit}."""
    return [(1 << LO_BIT[a] if a in LO_BIT else 0) | (1 << 8 + HI_BIT[a] if a in HI_BIT else 0)
            for a in range(16)]


def sel_table():
    """rtl/am2960_error_correct.v: address {ID, cs6, cs5, cs0} -> {hi_sel, lo_sel}."""
    t = []
    for a in range(64):
        c0, c5, c6, i = bit(a, 0), bit(a, 1), bit(a, 2), a >> 3
        lo, hi = {0: (not c5, c5),
                  2: (c6 and not c5, not c6 and c5),
                  3: (not c6 and not c5, c6 and c5),
                  4: (c0 and c6 and not c5, not c0 and not c6 and c5),
                  5: (not c0 and not c6 and not c5, c0 and c6 and c5),
                  6: (not c0 and c6 and not c5, c0 and not c6 and c5)}.get(
                      i, (c0 and not c6 and not c5, not c0 and c6 and c5))
        t.append(int(bool(lo)) | int(bool(hi)) << 1)
    return t


# ----------------------------------------------------------- subcircuits
def eq(c, a, k, w, out=None):
    out = out or c.tmp('eq')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=c.const(k, w), eq=out)
    return out


def control_logic(p):
    c = p.circuit('am2960_control_logic', 'control_logic')
    c.input('DL', 7), c.input('GENERATE_n'), c.input('CORRECT'), c.input('PASS_THRU')
    c.input('DIAG_MODE', 2), c.input('CODE_ID', 3)
    c.output('ID', 3), c.output('DM', 2)
    for n in ('CORR', 'PASS', 'GEN', 'INIT', 'CL_OPEN'):
        c.output(n)
    eq(c, 'CODE_ID', 1, 3, out='INTERNAL')
    dl_id, dl_dm, dl_corr, dl_pass = c.bits('DL', 7, [(0, 2), (3, 4), (5, 5), (6, 6)])
    c.mux('INTERNAL', ['CODE_ID', dl_id], out='ID', width=3)
    c.mux('INTERNAL', ['DIAG_MODE', dl_dm], out='DM', width=2)
    c.mux('INTERNAL', ['CORRECT', dl_corr], out='CORR')
    c.mux('INTERNAL', ['PASS_THRU', dl_pass], out='PASS')
    # INIT = DIAG MODE 11 and not PASS THRU (PASS THRU overrides). Each input
    # goes through one gate (buffer, buffer, NOT), so a simultaneous change of
    # DM and PASS reaches the AND at once and shows no transient Initialize.
    dm0, dm1 = c.split('DM', 2)
    c.AND(c.add_buf(dm0), c.add_buf(dm1), c.NOT('PASS'), out='INIT')
    c.NOT('GENERATE_n', out='GEN')
    eq(c, 'ID', 3, 3, out='CL_OPEN')
    return c


PARITY = dict(pa=(0, 1, 2, 4, 6, 8, 10, 12), pb=range(8), pc=range(8, 16),
              pd=(0, 3, 4, 7, 9, 10, 13, 15), pe=(0, 1, 5, 6, 7, 11, 12, 13),
              pf=(2, 3, 4, 5, 6, 7, 14, 15), pg1=(0, 4, 6, 7), pg2=(1, 2, 3, 5),
              pg3=(8, 9, 11, 14), pg4=(10, 12, 13, 15))


def check_bit_gen(p):
    c = p.circuit('am2960_check_bit_gen', 'check_bit_gen')
    c.input('D', 16), c.input('ID', 3), c.input('CB', 7), c.output('G', 7)
    d = c.split('D', 16)
    for n, bits in PARITY.items():
        c.XOR(*[d[k] for k in bits], out=n)
    ne, nd = c.NOT('pe', out='npe'), c.NOT('pd', out='npd')
    one = c.const(1)

    def row(b6, b5, b4, b3, b2, b1, b0):        # MSB first, as in the RTL
        return c.join([b0, b1, b2, b3, b4, b5, b6], [1] * 7)
    r000 = row(one, 'pc', 'pf', ne, nd, 'pa', c.XOR('pg2', 'pg3', out='g23'))
    r010 = row('pb', 'pc', 'pf', ne, nd, 'pa', c.XOR('pg1', 'pg3', out='g13'))
    r011 = c.XOR(row('pc', 'pc', 'pf', 'pe', 'pd', 'pa', c.XOR('pg2', 'pg4', out='g24')), 'CB',
                 width=7)
    r100 = row('pb', 'pc', 'pf', ne, nd, 'pa', 'g23')
    r101 = row('pb', 'pc', 'pf', 'pe', 'pd', 'pa', 'g23')
    rdef = row('pb', 'pc', 'pf', 'pe', 'pd', 'pa', c.XOR('pg1', 'pg4', out='g14'))
    c.mux('ID', [r000, rdef, r010, r011, r100, r101, rdef, rdef], out='G', width=7)
    return c


def syndrome_gen(p):
    c = p.circuit('am2960_syndrome_gen', 'syndrome_gen')
    c.input('G', 7), c.input('C', 7), c.input('DL', 8), c.input('CB', 7), c.input('ID', 3)
    c.input('DM', 2)
    for n in ('PASS', 'GEN', 'INIT'):
        c.input(n)
    c.output('SC', 7), c.output('S', 7)
    k = {v: c.const(v, 7) for v in (0x3F, 0x7F, 0x40, 0)}
    m = c.mux('ID', [k[0x3F], k[0], k[0x7F], k[0], k[0x3F], k[0], k[0x40], k[0x40]], out='M',
              width=7)
    dl60 = c.bits('DL', 8, [(0, 6)])[0]
    dl5, dl7 = c.bits('DL', 8, [(0, 5), (7, 7)])
    dlc = c.mux(eq(c, 'ID', 7, 3), [dl60, c.join([dl5, dl7], [6, 1])], out='DLC', width=7)
    nm = c.NOT(m, width=7)
    pass_sc = c.OR(c.AND('C', m, width=7), nm, width=7)
    diag_sc = c.OR(c.AND(dlc, m, width=7), nm, width=7)
    xor_dl = c.XOR('G', c.AND(dlc, m, width=7), width=7)
    xor_c = c.XOR('G', c.AND('C', m, width=7), width=7)
    gen01 = c.expr('GEN & %s' % eq(c, 'DM', 1, 2), out='GEN_DL')
    v = c.mux(eq(c, 'DM', 2, 2), [xor_c, xor_dl], width=7)             # Tables XVI, XVII
    v = c.mux(c.OR('GEN', 'INIT'), [v, 'G'], width=7)                  # Table XV
    v = c.mux(gen01, [v, diag_sc], width=7)                            # Table XVIII
    v = c.mux('PASS', [v, pass_sc], width=7)                           # Table XIX
    cb_sel = c.expr('%s & (PASS | GEN_DL)' % eq(c, 'ID', 3, 3))
    c.mux(cb_sel, [v, 'CB'], out='SC', width=7)                        # column 011
    sc = c.split('SC', 7)
    s6 = c.AND(sc[6], c.NOT(eq(c, 'ID', 0, 3)))
    c.join(sc[:6] + [s6], [1] * 7, out='S')
    return c


def error_detect(p):
    c = p.circuit('am2960_error_detect', 'error_detect')
    c.input('S', 7), c.input('CB', 7), c.input('ID', 3), c.input('FORCED')
    c.output('ERROR_n'), c.output('MULT_n')
    i1, i2 = c.bits('ID', 3, [(1, 1), (2, 2)])
    tome_cb = c.OR(eq(c, 'ID', 2, 3), i2)
    ts = c.mux(tome_cb, ['S', 'CB'], out='TS', width=7)
    c.rom(ts, 'TOME', 7, 1, tome_table(), label='TOME')
    s = c.split('S', 7)
    c.expr('%s & (%s | %s) | %s' % (s[6], i1, i2, c.OR(*s[:6])), out='ERR')
    c.XOR(c.AND(s[6], i1), *s[:6], out='PAR')
    c.expr('FORCED | ~ERR', out='ERROR_n')
    single = c.expr('ERR & ~PAR | TOME')
    c.expr('FORCED | ~%s' % c.mux(i2, [single, 'TOME']), out='MULT_n')
    return c


def error_correct(p):
    c = p.circuit('am2960_error_correct', 'error_correct')
    c.input('D', 16), c.input('S', 7), c.input('CB', 7), c.input('ID', 3)
    for n in ('CORR', 'GEN', 'PASS', 'INIT'):
        c.input(n)
    c.output('DOL_IN', 16)
    use_s = c.OR(eq(c, 'ID', 0, 3), eq(c, 'ID', 3, 3))
    cs = c.split(c.mux(use_s, ['CB', 'S'], out='CS', width=7), 7)
    c.rom(c.join([cs[3], cs[4], cs[1], cs[2]], [1] * 4), 'BITS', 4, 16, bitdec_table(),
          label='BIT')
    c.rom(c.join([cs[0], cs[5], cs[6], 'ID'], [1, 1, 1, 3]), 'SEL', 6, 2, sel_table(),
          label='BYTE')
    lo_sel, hi_sel = c.split('SEL', 2)
    fix = c.AND('BITS', c.join([lo_sel] * 8 + [hi_sel] * 8, [1] * 16), out='FIX', width=16)
    do_fix = c.expr('CORR & ~GEN & ~PASS & ~INIT', out='DO_FIX')
    v = c.mux(do_fix, ['D', c.XOR('D', fix, width=16)], width=16)
    c.mux('INIT', [v, c.const(0, 16)], out='DOL_IN', width=16)
    return c


def core(p):
    c = p.circuit('am2960_core', 'core')
    for n, w in (('d', 16), ('c', 7), ('dl', 16), ('CB', 7), ('GENERATE_n', 1), ('CORRECT', 1),
                 ('PASS_THRU', 1), ('DIAG_MODE', 2), ('CODE_ID', 3)):
        c.input(n, w)
    for n, w in (('SC', 7), ('ERROR_n', 1), ('MULT_n', 1), ('dol_in', 16), ('init', 1),
                 ('cl_open', 1)):
        c.output(n, w)
    dl_lo, dl_hi = c.bits('dl', 16, [(0, 7), (8, 14)])
    c.sub(control_logic(p), DL=dl_hi, GENERATE_n='GENERATE_n', CORRECT='CORRECT',
          PASS_THRU='PASS_THRU', DIAG_MODE='DIAG_MODE', CODE_ID='CODE_ID', ID='id', DM='dm',
          CORR='corr', PASS='pass', GEN='gen', INIT='init', CL_OPEN='cl_open')
    c.sub(check_bit_gen(p), D='d', ID='id', CB='CB', G='g')
    c.sub(syndrome_gen(p), G='g', C='c', DL=dl_lo, CB='CB', ID='id', DM='dm', PASS='pass',
          GEN='gen', INIT='init', SC='SC', S='s')
    c.sub(error_detect(p), S='s', CB='CB', ID='id', FORCED=c.OR('gen', 'init', 'pass'),
          ERROR_n='ERROR_n', MULT_n='MULT_n')
    c.sub(error_correct(p), D='d', S='s', CB='CB', ID='id', CORR='corr', GEN='gen',
          PASS='pass', INIT='init', DOL_IN='dol_in')
    return c


def latch(p, w, clocked):
    name = 'am2960_%slatch%d' % ('clk_' if clocked else '', w)
    c = p.circuit(name, 'latch %d' % w)
    if clocked:
        c.input('CLK')
    c.input('EN'), c.input('CLR'), c.input('D', w), c.output('Q', w)
    if clocked:
        # Q = CLR ? 0 : EN ? D : R; R loads Q on each CLK rise
        c.add('Register', [('width', w)], label='R', q='R', d='Q', clk='CLK')
        c.mux('CLR', [c.mux('EN', ['R', 'D'], width=w), c.const(0, w)], out='Q', width=w)
    else:
        c.add('Register', [('width', w), ('trigger', 'high')], label='L', q='Q', d='D',
              clk='EN', clr='CLR')
    return c


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    if clocked:
        t.input('CLK')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(core(p), d='dil', c='cl', dl='dl', CB='CB', GENERATE_n='GENERATE_n',
          CORRECT='CORRECT', PASS_THRU='PASS_THRU', DIAG_MODE='DIAG_MODE', CODE_ID='CODE_ID',
          SC='SC', ERROR_n='ERROR_n', MULT_n='MULT_n', dol_in='dol_in', init='init',
          cl_open='cl_open')
    l16, l7 = latch(p, 16, clocked), latch(p, 7, clocked)
    clk = {'CLK': 'CLK'} if clocked else {}
    zero = t.const(0)
    t.sub(l16, EN='LE_IN', CLR='init', D='DATA_in', Q='dil', **clk)
    t.sub(l7, EN=t.OR('LE_IN', 'cl_open'), CLR=zero, D='CB', Q='cl', **clk)
    t.sub(l16, EN='LE_DIAG', CLR=zero, D='DATA_in', Q='dl', **clk)
    t.sub(l16, EN='LE_OUT', CLR=zero, D='dol_in', Q='DATA_out', **clk)
    t.NOT('OE_BYTE0_n', out='DATA_oe0')
    t.NOT('OE_BYTE1_n', out='DATA_oe1')
    t.NOT('OE_SC_n', out='SC_oe')
    return t


def build():
    p = circ.Project('am2960')
    top(p, 'am2960', 'Am2960', False)
    return p


def stimulus(lines, seed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen1(lines, seed)
    for line in buf.getvalue().split('\n')[:-1]:
        yield [int(x, 16) for x in line.split()]


def expected(chip, vals):
    o = chip.step(*vals)
    e = {n: o[n] for n, _ in PINS_OUT}
    if chip.dol_known != 0xFFFF:
        del e['DATA_out']                       # unspecified by the datasheet
    return e


def vectors(lines=3000, seed=1):
    chip = model.Chip()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    les = dict(LE_IN=0, LE_OUT=0, LE_DIAG=0)
    # Pins start at 0: begin with the Initialize mode and the output latch
    # open, so every latch matches the model's reset state.
    v.row(dict(DATA_in=0, CB=0, LE_IN=1, LE_OUT=1, LE_DIAG=1, GENERATE_n=1, CORRECT=0,
               PASS_THRU=0, DIAG_MODE=3, CODE_ID=0, OE_BYTE0_n=0, OE_BYTE1_n=0, OE_SC_n=0))
    prev = dict(DATA_in=0, CB=0, GENERATE_n=1, CORRECT=0, PASS_THRU=0, DIAG_MODE=3, CODE_ID=0,
                OE_BYTE0_n=0, OE_BYTE1_n=0, OE_SC_n=0)
    for vals in stimulus(lines, seed):
        s = dict(zip(FIELDS, vals))
        v.row(dict(prev, **les))
        # Through PASS THRU = 1, DIAG MODE = 00 (and the new CODE ID): no mix
        # of old and new control values on the way decodes as Initialize.
        v.row(dict(prev, PASS_THRU=1, DIAG_MODE=0, **les))
        v.row(dict(prev, PASS_THRU=1, DIAG_MODE=0, CODE_ID=s['CODE_ID'], **les))
        v.row(dict(s, **les))
        v.row(dict(s, **expected(chip, vals)))
        prev = s
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2960.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
