#!/usr/bin/env python3
"""Reference model of the Am29203 four-bit superslice, for checking the RTL.

Written from the Am29203 datasheet (docs/Am29203_1985-databook.pdf, AMD 1985
databook pp. 5-336..5-354) independently of the RTL. The RTL is written as
gate-level equations and multiplexers. This model is driven by transcriptions
of Tables 1-5, kept below as data and evaluated by name: the ALU from the
integer formulas of Tables 2 and 4, and the carries from the Gi/Pi columns of
Table 5 with the look-ahead equations in its footnotes. The selftest checks
that the two halves of the transcription agree with each other, then runs
multiply, divide, normalize, increment and sign/magnitude microprograms on a
16-bit array and checks the arithmetic, then the Am29203 additions: BCD add
and subtract, decrement by two, BCD divide by two, and BCD <-> binary
conversion programs.

This file started as a copy of ../Am2903/tools/am2903_model.py (the Am2903
reading is unchanged) and was extended from the Am29203 tables, separately
from the RTL.

Usage:
    am29203_model.py selftest
    am29203_model.py gen CYCLES SEED > stim.txt      (one slice, random)
    am29203_model.py sweep SEED > stim.txt           (one slice, every I x position)
    am29203_model.py check stim.txt trace.txt
    am29203_model.py cgen CYCLES SEED > stim.txt     (four-slice array, random + programs)
    am29203_model.py ccheck stim.txt trace.txt

Single-slice stimulus lines (hex):
    I IEN_n A B WE_n EA DA OEB_n DB_in CN OEY_n Y_in LSS_n WRITE_MSS_in
    Zext SIO0_in SIO3_in QIO0_in QIO3_in
  The testbench ties Z_in = Z_out & Zext (open-collector line with one other
  driver).
Single-slice trace lines (hex), written by tb/tb_am29203.v:
    Y_out Y_oe DB_out DB_oe DA_out DA_oe CN4 G_n_N P_n_OVR Z_out Z_in WRITE_MSS_out
    WRITE_MSS_oe SIO0_out SIO0_oe SIO3_out SIO3_oe QIO0_out QIO0_oe
    QIO3_out QIO3_oe Q SC RAM0 .. RAM15
  Everything up to QIO3_oe is sampled before the rising edge of CP; Q, the
  sign compare flip-flop and the RAM after it. An _out is compared only while
  its _oe is HIGH.

Cascade stimulus lines (hex), see tb/tb_am29203_cascade.v:
    I IEN_n A B EA DA OEB_n DB_in CN OEY_n Y_in Zext
    SIO0_ext SIO15_ext QIO0_ext QIO15_ext LINK CNZ (DA, DB_in, Y_in 16 bits)
  LINK ties the array's end shift pins crosswise for double-length shifts:
  bit 0 links SIO0 <-> QIO15, bit 1 links QIO0 <-> SIO15. CNZ takes the LSS
  carry-in from the Z line.
Cascade trace lines (hex):
    Y CN16 N OVR Z WRITE G_n P_n SIO0 SIO15 QIO0 QIO15 Q SC RAM0 .. RAM15
  Y is the Y bus, G_n and P_n are 3-bit fields from the three lower slices,
  the four end pins are the values on the board lines.
"""
import random
import sys

M = 0xF


def bit(x, n):
    return (x >> n) & 1


def NOT(x):
    return x ^ 1


# ------------------------------------------------------------------ Table 1
# (EA, I0, OEB_n) -> (R, S). 'DB' is the DB pins, which carry RAM B while the
# chip drives them (OEB_n LOW), so the L/L/L row reads RAM output B.
TABLE1 = {
    (0, 0, 0): ('RAMA', 'DB'), (0, 0, 1): ('RAMA', 'DB'), (0, 1, None): ('RAMA', 'Q'),
    (1, 0, 0): ('DA', 'DB'),   (1, 0, 1): ('DA', 'DB'),   (1, 1, None): ('DA', 'Q'),
}

# ------------------------------------------------------------------ Table 2
# I4..I1 -> F. Integer formulas, C = Cn; written exactly as the table.
TABLE2 = {
    0x0: 'HIGH',          # I0 HIGH (I0 LOW is a special function)
    0x1: 'S-R-1+C', 0x2: 'R-S-1+C', 0x3: 'R+S+C', 0x4: 'S+C',
    0x5: '~S+C',    0x6: 'R+C',     0x7: '~R+C',
    0x8: 'LOW',     0x9: '~R&S',    0xA: '~(R^S)', 0xB: 'R^S',
    0xC: 'R&S',     0xD: '~(R|S)',  0xE: '~(R&S)', 0xF: 'R|S',
}

# ------------------------------------------------------------------ Table 3
# Destination control, I8..I5, when not a special function.
# Columns: SIO3 (MSS, other), Y3 (MSS, other), Y2 (MSS, other), Y1, Y0, SIO0,
#          WRITE, Q function, QIO3, QIO0.
# 'IN' = input pin, 'Z' = high impedance, 'PAR' = parity.
T3COLS = ('sio3_m', 'sio3_o', 'y3_m', 'y3_o', 'y2_m', 'y2_o', 'y1', 'y0',
          'sio0', 'write', 'q', 'qio3', 'qio0')
TABLE3 = {
    0x0: ('IN', 'IN', 'F3', 'SIO3', 'SIO3', 'F3', 'F2', 'F1', 'F0', 'L', 'HOLD', 'Z', 'Z'),
    0x1: ('IN', 'IN', 'SIO3', 'SIO3', 'F3', 'F3', 'F2', 'F1', 'F0', 'L', 'HOLD', 'Z', 'Z'),
    0x2: ('IN', 'IN', 'F3', 'SIO3', 'SIO3', 'F3', 'F2', 'F1', 'F0', 'L', 'Q/2', 'IN', 'Q0'),
    0x3: ('IN', 'IN', 'SIO3', 'SIO3', 'F3', 'F3', 'F2', 'F1', 'F0', 'L', 'Q/2', 'IN', 'Q0'),
    0x4: ('IN', 'IN', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'PAR', 'L', 'HOLD', 'Z', 'Z'),
    0x5: ('IN', 'IN', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'PAR', 'H', 'Q/2', 'IN', 'Q0'),
    0x6: ('IN', 'IN', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'PAR', 'H', 'F', 'Z', 'Z'),
    0x7: ('IN', 'IN', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'PAR', 'L', 'F', 'Z', 'Z'),
    0x8: ('F2', 'F3', 'F3', 'F2', 'F1', 'F1', 'F0', 'SIO0', 'IN', 'L', 'HOLD', 'Z', 'Z'),
    0x9: ('F3', 'F3', 'F2', 'F2', 'F1', 'F1', 'F0', 'SIO0', 'IN', 'L', 'HOLD', 'Z', 'Z'),
    0xA: ('F2', 'F3', 'F3', 'F2', 'F1', 'F1', 'F0', 'SIO0', 'IN', 'L', '2Q', 'Q3', 'IN'),
    0xB: ('F3', 'F3', 'F2', 'F2', 'F1', 'F1', 'F0', 'SIO0', 'IN', 'L', '2Q', 'Q3', 'IN'),
    0xC: ('F3', 'F3', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'Z', 'H', 'HOLD', 'Z', 'Z'),
    0xD: ('F3', 'F3', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'Z', 'H', '2Q', 'Q3', 'IN'),
    0xE: ('SIO0', 'SIO0', 'SIO0', 'SIO0', 'SIO0', 'SIO0', 'SIO0', 'SIO0', 'IN', 'L', 'HOLD', 'Z', 'Z'),
    0xF: ('F3', 'F3', 'F3', 'F3', 'F2', 'F2', 'F1', 'F0', 'Z', 'L', 'HOLD', 'Z', 'Z'),
}

# ------------------------------------------------------------------ Table 4
# Special functions (I4..I0 all LOW), I8..I5. 'alu' is (Z LOW, Z HIGH).
# 'y' is (Y3 other slices, Y2, Y1, Y0); 'y3_m' is Y3 at the MSS (Notes 1-3).
# All valid special functions have WRITE LOW. Odd codes are "not valid".
LOG_F2 = ('SIO3', 'F3', 'F2', 'F1')
F_Y = ('F3', 'F2', 'F1', 'F0')
LOG_2F = ('F2', 'F1', 'F0', 'SIO0')
TABLE4 = {
    0x0: dict(alu=('S+C', 'R+S+C'), y=LOG_F2, y3_m='CN4',
              sio3=('Z', 'IN'), sio0='F0', q='Q/2', qio3='IN', qio0='Q0'),
    0x2: dict(alu=('S+C', 'R+S+C'), y=LOG_F2, y3_m='F3^OVR',
              sio3=('Z', 'IN'), sio0='F0', q='Q/2', qio3='IN', qio0='Q0'),
    0x4: dict(alu=('S+1+C', 'S+1+C'), y=F_Y, y3_m='F3',
              sio3=('IN', 'IN'), sio0='PAR', q='HOLD', qio3='Z', qio0='Z'),
    0x5: dict(alu=('S+C', '~S+C'), y=F_Y, y3_m='S3^F3',
              sio3=('IN', 'IN'), sio0='PAR', q='HOLD', qio3='Z', qio0='Z'),
    0x6: dict(alu=('S+C', 'S-R-1+C'), y=LOG_F2, y3_m='F3^OVR',
              sio3=('Z', 'IN'), sio0='F0', q='Q/2', qio3='IN', qio0='Q0'),
    0x8: dict(alu=('S+C', 'S+C'), y=F_Y, y3_m='F3',
              sio3=('F3', 'F3'), sio0='Z', q='2Q', qio3='Q3', qio0='IN'),
    0xA: dict(alu=('S+C', 'S+C'), y=LOG_2F, y3_m='F2',
              sio3=('R3^F3', 'F3'), sio0='IN', q='2Q', qio3='Q3', qio0='IN'),
    0xC: dict(alu=('S+R+C', 'S-R-1+C'), y=LOG_2F, y3_m='F2',
              sio3=('NOT(R3^F3)', 'F3'), sio0='IN', q='2Q', qio3='Q3', qio0='IN'),
    0xE: dict(alu=('S+R+C', 'S-R-1+C'), y=F_Y, y3_m='F3',
              sio3=('F3', 'F3'), sio0='Z', q='2Q', qio3='Q3', qio0='IN'),
    # Am29203 additions (the Am2903's "not valid" codes). Note 4 and Note 5
    # functions are BCD2BIN(S) and BIN2BCD(S); the BCD adds and subtracts are
    # BCDADD and BCDSUB (Note 6). 'LOG_F2' with Y3 = SIO3 at the MSS too.
    0x1: dict(alu=('BCD2BIN(S)', 'BCD2BIN(S)'), y=LOG_F2, y3_m='SIO3',
              sio3=('IN', 'IN'), sio0='F0', q='Q/2', qio3='IN', qio0='Q0'),
    (0x1, 1): dict(alu=('BCD2BIN(S)', 'BCD2BIN(S)'), y=LOG_F2, y3_m='SIO3',
                   sio3=('IN', 'IN'), sio0='F0', q='HOLD', qio3='Z', qio0='Q0'),
    0x3: dict(alu=('S-2+C', 'S-2+C'), y=F_Y, y3_m='F3',
              sio3=('Z', 'Z'), sio0='PAR', q='HOLD', qio3='Z', qio0='Z'),
    0x7: dict(alu=('BCD2BIN(S)', 'BCD2BIN(S)'), y=F_Y, y3_m='F3',
              sio3=('Z', 'Z'), sio0='PAR', q='HOLD', qio3='Z', qio0='Z'),
    0x9: dict(alu=('BIN2BCD(S)', 'BIN2BCD(S)'), y=LOG_2F, y3_m='F2',
              sio3=('F3', 'F3'), sio0='IN', q='2Q', qio3='Q3', qio0='IN'),
    (0x9, 1): dict(alu=('BIN2BCD(S)', 'BIN2BCD(S)'), y=LOG_2F, y3_m='F2',
                   sio3=('F3', 'F3'), sio0='IN', q='HOLD', qio3='Z', qio0='IN'),
    0xB: dict(alu=('BCDADD(R,S,C)', 'BCDADD(R,S,C)'), y=F_Y, y3_m='F3',
              sio3=('0', '0'), sio0='Z', q='HOLD', qio3='Z', qio0='Z'),
    0xD: dict(alu=('BCDSUB(R,S,C)', 'BCDSUB(R,S,C)'), y=F_Y, y3_m='F3',
              sio3=('0', '0'), sio0='Z', q='HOLD', qio3='Z', qio0='Z'),
    0xF: dict(alu=('BCDSUB(S,R,C)', 'BCDSUB(S,R,C)'), y=F_Y, y3_m='F3',
              sio3=('0', '0'), sio0='Z', q='HOLD', qio3='Z', qio0='Z'),
}
# Figure B: the sign compare flip-flop loads R3 ^ F3 on special functions A
# and C while IEN is LOW; the sign compare signal is its Q-bar output.
SC_LOAD = (0xA, 0xC)

# Special functions with I4 HIGH (I4..I0 = 10000): only codes 1 and 9.
SF_I4 = (0x1, 0x9)

# ------------------------------------------------------------------ Table 5
# Gi, Pi (i = 0..3) as bitwise expressions on the 4-bit R and S.
# Non-special rows, by I4..I1 (row 0 is I0 HIGH):
GP_FN = {
    0x0: ('0', '1'),
    0x1: ('~R&S', '~R|S'), 0x2: ('R&~S', 'R|~S'), 0x3: ('R&S', 'R|S'),
    0x4: ('0', 'S'), 0x5: ('0', '~S'), 0x6: ('0', 'R'), 0x7: ('0', '~R'),
    0x8: ('0', '1'), 0x9: ('~R&S', '1'), 0xA: ('R&S', 'R|S'), 0xB: ('~R&S', 'R|S'),
    0xC: ('R&S', '1'), 0xD: ('~R&~S', '1'), 0xE: ('R&S', '1'), 0xF: ('~R&~S', '1'),
}
# Special rows, by I8..I5: ((Gi, Pi) if Z LOW, (Gi, Pi) if Z HIGH).
# Row 4 follows Notes 1 and 2 and depends on LSS; see gp_special().
GP_SF = {
    0x0: (('0', 'S'), ('R&S', 'R|S')),
    0x2: (('0', 'S'), ('R&S', 'R|S')),
    0x5: (('0', 'S'), ('0', '~S')),
    0x6: (('0', 'S'), ('~R&S', '~R|S')),
    0x8: (('0', 'S'), ('0', 'S')),
    0xA: (('0', 'S'), ('0', 'S')),
    0xC: (('R&S', 'R|S'), ('~R&S', '~R|S')),
    0xE: (('R&S', 'R|S'), ('~R&S', '~R|S')),
    0x1: (('0', 'S'), ('0', 'S')), (0x1, 1): (('0', 'S'), ('0', 'S')),
    0x7: (('0', 'S'), ('0', 'S')),
    0x9: (('0', 'S'), ('0', 'S')), (0x9, 1): (('0', 'S'), ('0', 'S')),
    0xB: (('R&S', 'R|S'), ('R&S', 'R|S')),
    0xD: (('R&~S', 'R|~S'), ('R&~S', 'R|~S')),
    0xF: (('~R&S', '~R|S'), ('~R&S', '~R|S')),
}

# Z pin, by slice position (MSS, IS, LSS). 'ZD' = Y0'Y1'Y2'Y3' (zero detect),
# 'IN' = input (open collector off).
Z_NORMAL = ('ZD', 'ZD', 'ZD')
Z_SF = {
    0x0: ('IN', 'IN', 'Q0'), 0x2: ('IN', 'IN', 'Q0'), 0x4: ('ZD', 'ZD', 'ZD'),
    0x5: ('S3', 'IN', 'IN'), 0x6: ('IN', 'IN', 'Q0'), 0x8: ('QZ', 'QZ', 'QZ'),
    0xA: ('QFZ', 'QFZ', 'QFZ'), 0xC: ('SC', 'IN', 'IN'), 0xE: ('SC', 'IN', 'IN'),
    0x9: ('QZ', 'QZ', 'QZ'), (0x9, 1): ('QZ', 'QZ', 'QZ'),
}
# MSS-only status overrides (Table 5 Notes 3 and 4 and the N column).
MSS_SF = {
    0x8: dict(cn4='Q3^Q2', ovr='Q2^Q1', n='Q3'),
    0xA: dict(cn4='F3^F2', ovr='F2^F1', n='F3'),
}


def ev_bits(expr, r, s):
    """A Table 5 Gi/Pi entry as a 4-bit vector."""
    if expr == '0':
        return 0
    if expr == '1':
        return M
    return eval(expr, {}, {'R': r, 'S': s}) & M


def BCD2BIN(s):
    """Table 4 Note 4: S if less than 8, else S minus 3."""
    return s if s < 8 else s - 3


def BIN2BCD(s):
    """Table 4 Note 5: S if less than 5, else S plus 3, modulo 16."""
    return s if s < 5 else (s + 3) & M


def dec_gp(r, s):
    """Table 5 Notes 8 and 9: decimal P and G for BCD add, from Gi = Ri.Si and
    Pi = Ri + Si. Note 9 is printed with a factor (G0' + G1'); that makes 3 + 3
    generate and 5 + 5 not, so it is read as (G0' + G2') (open issue)."""
    G = [bit(r, i) & bit(s, i) for i in range(4)]
    P = [bit(r, i) | bit(s, i) for i in range(4)]
    p = (P[0] & P[3]) | (P[0] & G[2]) | (P[0] & G[1] & P[2])
    g = G[3] | (G[0] & G[1] & P[2]) | (G[0] & G[2]) | (P[1] & G[2]) | \
        (P[3] & (P[1] | P[2] | G[0]))
    return g, p


def BCDADD(r, s, c):
    """R + S + Cn in BCD (Note 6): the binary sum, plus 6 when the decimal
    carry (Notes 8, 9) is set."""
    g, p = dec_gp(r, s)
    t = r + s + c
    return (t + 6) & M if (g | (p & c)) else t & M


def BCDSUB(a, b, c):
    """A - B - 1 + Cn in BCD (Note 6): A + ~B + Cn in binary, minus 6 when it
    borrows (no carry out)."""
    t = a + (M ^ b) + c
    return t & M if t > M else (t - 6) & M


ALU_FN = {'BCD2BIN': BCD2BIN, 'BIN2BCD': BIN2BCD, 'BCDADD': BCDADD, 'BCDSUB': BCDSUB}


def ev_alu(expr, r, s, c):
    """A Table 2/4 ALU entry: (F, is_arithmetic)."""
    if expr == 'HIGH':
        return M, False
    if expr == 'LOW':
        return 0, False
    arith = '+' in expr or expr.startswith(('BCD', 'BIN'))
    return eval(expr, dict(ALU_FN), {'R': r, 'S': s, 'C': c}) & M, arith


def lookahead(g, p, cn):
    """Table 5 footnotes: G, P, Cn+3, and Cn+4 = G v P.Cn."""
    G = [bit(g, i) for i in range(4)]
    P = [bit(p, i) for i in range(4)]
    gg = G[3] | (G[2] & P[3]) | (G[1] & P[2] & P[3]) | (G[0] & P[1] & P[2] & P[3])
    pp = P[3] & P[2] & P[1] & P[0]
    cn3 = G[2] | (G[1] & P[2]) | (G[0] & P[1] & P[2]) | (cn & P[0] & P[1] & P[2])
    return gg, pp, cn3, gg | (pp & cn)


def gp_special(sf, z, lss):
    if sf == 0x4:
        return ('S&1', 'S|1') if lss else ('0', 'S')   # Notes 1 and 2
    if sf == 0x3:
        return ('S&14', 'S|14') if lss else ('S', '1')  # Notes 6 and 7
    return GP_SF[sf][z]


class Slice:
    def __init__(self):
        self.q = 0
        self.sc = 0
        self.ram = [0] * 16

    def copy(self):
        n = Slice()
        n.q, n.sc, n.ram = self.q, self.sc, list(self.ram)
        return n


def pin(spec, nm):
    """Table entry -> (out, oe). 'IN'/'Z' are not driven."""
    if spec in ('IN', 'Z'):
        return 0, 0
    return eval(spec, {'NOT': NOT}, nm) & 1, 1


def slice_eval(st, p, pos):
    """Combinational outputs of one slice. p holds the pin inputs (Z_in is
    the line value). pos is 'MSS', 'IS' or 'LSS'."""
    I = p['I']
    sf = I >> 5
    fn = (I >> 1) & 0xF
    i0 = I & 1
    i4 = (I >> 4) & 1
    special = (I & 0xF) == 0 and (not i4 or sf in SF_I4)
    key = (sf, 1) if special and i4 else sf
    mss, lss = pos == 'MSS', pos == 'LSS'
    o = {}

    o['Y_oe'] = NOT(p['OEY_n'])
    o['DB_oe'] = NOT(p['OEB_n'])
    o['DB_out'] = st.ram[p['B']]
    o['DA_oe'] = NOT(p['EA'])        # EA LOW: RAM A drives the DA pins
    o['DA_out'] = st.ram[p['A']]
    db = st.ram[p['B']] if o['DB_oe'] else p['DB_in']
    rs = TABLE1[(p['EA'], i0, None if i0 else p['OEB_n'])]
    src = {'RAMA': st.ram[p['A']], 'DA': p['DA'], 'DB': db, 'Q': st.q}
    r, s = src[rs[0]], src[rs[1]]
    z = p['Z_in']
    c = p['CN']

    # ALU and carries
    if special:
        row = TABLE4[key]
        alu = row['alu'][z]
        if sf == 0x4 and not lss:
            alu = 'S+C'                  # the +1 enters at the LSS only
        if sf == 0x3:                    # -2 at the LSS, -1 (borrow) elsewhere
            alu = 'S+14+C' if lss else 'S+15+C'
        gexp, pexp = gp_special(key, z, lss)
    else:
        row = None
        alu = TABLE2[fn]
        gexp, pexp = GP_FN[fn]
    f, arith = ev_alu(alu, r, s, c)
    g, pp, cn3, cn4 = lookahead(ev_bits(gexp, r, s), ev_bits(pexp, r, s), c)
    ovr = cn3 ^ cn4
    if not arith:
        cn4_pin, ovr_pin = 0, 0
    else:
        cn4_pin, ovr_pin = cn4, ovr
    n_pin = bit(f, 3)

    nm = {'F%d' % i: bit(f, i) for i in range(4)}
    nm.update({'Q%d' % i: bit(st.q, i) for i in range(4)})
    nm.update({'R3': bit(r, 3), 'S3': bit(s, 3), 'SIO0': p['SIO0_in'],
               'SIO3': p['SIO3_in'], 'CN4': cn4, 'OVR': ovr})
    nm['PAR'] = nm['F0'] ^ nm['F1'] ^ nm['F2'] ^ nm['F3'] ^ nm['SIO3']

    if special and sf in MSS_SF and mss:
        ov = MSS_SF[sf]
        cn4_pin = eval(ov['cn4'], {}, nm)
        ovr_pin = eval(ov['ovr'], {}, nm)
        n_pin = eval(ov['n'], {}, nm)
    if special and sf == 0x5 and mss and z:
        n_pin = nm['F3'] ^ nm['S3']
    o['CN4'] = cn4_pin
    o['G_n_N'] = n_pin if mss else NOT(g)
    o['P_n_OVR'] = ovr_pin if mss else NOT(pp)
    if special and key == 0xB:           # BCD add: decimal G, P on every slice
        dg, dp = dec_gp(r, s)
        o['CN4'] = dg | (dp & c)
        o['G_n_N'], o['P_n_OVR'] = NOT(dg), NOT(dp)
    if special and isinstance(key, tuple):   # multiprecision BCD/binary (I4 HIGH)
        o['CN4'] = 0
        o['P_n_OVR'] = 0

    # Shifter, Q and WRITE
    if special:
        ysp = list(row['y'])
        if mss:
            ysp[0] = row['y3_m']
        sio3 = row['sio3'][0 if mss else 1]
        sio0, qfn, qio3, qio0 = row['sio0'], row['q'], row['qio3'], row['qio0']
        write = row.get('write', 'L')
    else:
        t = dict(zip(T3COLS, TABLE3[sf]))
        ysp = [t['y3_m'] if mss else t['y3_o'], t['y2_m'] if mss else t['y2_o'],
               t['y1'], t['y0']]
        sio3 = t['sio3_m'] if mss else t['sio3_o']
        sio0, qfn, qio3, qio0, write = t['sio0'], t['q'], t['qio3'], t['qio0'], t['write']
    y = 0
    for k, e in enumerate(ysp):
        y |= (eval(e, {'NOT': NOT}, nm) & 1) << (3 - k)
    o['Y_out'] = y
    o['SIO3_out'], o['SIO3_oe'] = pin(sio3, nm)
    o['SIO0_out'], o['SIO0_oe'] = pin(sio0, nm)
    o['QIO3_out'], o['QIO3_oe'] = pin(qio3, nm)
    o['QIO0_out'], o['QIO0_oe'] = pin(qio0, nm)
    o['WRITE_MSS_out'] = int(write == 'H')     # not gated by IEN on the Am29203
    o['WRITE_MSS_oe'] = int(lss)

    # Z
    ypin = y if o['Y_oe'] else p['Y_in']
    zspec = (Z_SF[key] if special and key in Z_SF else Z_NORMAL)[('MSS', 'IS', 'LSS').index(pos)]
    o['Z_out'] = {'ZD': int(ypin == 0), 'IN': 1, 'Q0': bit(st.q, 0), 'S3': nm['S3'],
                  'QZ': int(st.q == 0), 'QFZ': int(st.q == 0 and f == 0),
                  'SC': NOT(st.sc)}[zspec]
    if p['OEY_n']:
        o['Z_out'] = 1                   # Z is HIGH while OEY is HIGH

    # Next state
    nx = st.copy()
    if not p['WE_n'] and not p['IEN_n']:      # IEN HIGH blocks the RAM write
        nx.ram[p['B']] = ypin
    if not p['IEN_n']:
        if qfn == 'Q/2':
            nx.q = (p['QIO3_in'] << 3) | (st.q >> 1)
        elif qfn == '2Q':
            nx.q = ((st.q << 1) & M) | p['QIO0_in']
        elif qfn == 'F':
            nx.q = f
        if special and sf in SC_LOAD:
            nx.sc = nm['R3'] ^ nm['F3']
    o['_f'] = f
    return o, nx


def position(lss_n, wm_in):
    if not lss_n:
        return 'LSS'
    return 'IS' if wm_in else 'MSS'


# ------------------------------------------------------------------ single slice
STIM = ('I', 'IEN_n', 'A', 'B', 'WE_n', 'EA', 'DA', 'OEB_n', 'DB_in', 'CN', 'OEY_n',
        'Y_in', 'LSS_n', 'WRITE_MSS_in', 'Zext', 'SIO0_in', 'SIO3_in', 'QIO0_in', 'QIO3_in')
TRACE = ('Y_out', 'Y_oe', 'DB_out', 'DB_oe', 'DA_out', 'DA_oe', 'CN4', 'G_n_N', 'P_n_OVR', 'Z_out', 'Z_in',
         'WRITE_MSS_out', 'WRITE_MSS_oe', 'SIO0_out', 'SIO0_oe', 'SIO3_out', 'SIO3_oe',
         'QIO0_out', 'QIO0_oe', 'QIO3_out', 'QIO3_oe', 'Q', 'SC') + \
        tuple('RAM%d' % k for k in range(16))
# Outputs only meaningful while their enable is HIGH.
MASKED = {'Y_out': 'Y_oe', 'DB_out': 'DB_oe', 'DA_out': 'DA_oe', 'WRITE_MSS_out': 'WRITE_MSS_oe',
          'SIO0_out': 'SIO0_oe', 'SIO3_out': 'SIO3_oe', 'QIO0_out': 'QIO0_oe',
          'QIO3_out': 'QIO3_oe'}


def settle_z(st, p, pos, zext):
    """Resolve the open-collector Z line: Z_in = Z_out & Zext."""
    p['Z_in'] = zext
    for _ in range(4):
        o, nx = slice_eval(st, p, pos)
        z = o['Z_out'] & zext
        if z == p['Z_in']:
            o['Z_in'] = z
            return o, nx
        p['Z_in'] = z
    raise RuntimeError('Z line does not settle')


def run_slice(lines):
    st = Slice()
    rows = []
    for ln in lines:
        v = [int(x, 16) for x in ln.split()]
        p = dict(zip(STIM, v))
        o, st = settle_z(st, p, position(p['LSS_n'], p['WRITE_MSS_in']), p['Zext'])
        o['Q'], o['SC'] = st.q, st.sc
        for k in range(16):
            o['RAM%d' % k] = st.ram[k]
        rows.append(o)
    return rows


def rand_i(rng):
    if rng.random() < 0.35:                      # special functions
        sf = rng.randrange(16)
        i4 = int(sf in SF_I4 and rng.random() < 0.3)
        return (sf << 5) | (i4 << 4)
    return rng.randrange(512)


def stim_line(rng, i=None, pos=None):
    i = rand_i(rng) if i is None else i
    pos = rng.choice(['LSS', 'IS', 'MSS']) if pos is None else pos
    lss_n = int(pos != 'LSS')
    wm = int(pos != 'MSS') if lss_n else rng.randrange(2)
    v = [i, int(rng.random() < 0.15), rng.randrange(16), rng.randrange(16),
         int(rng.random() < 0.3), rng.randrange(2), rng.randrange(16),
         rng.randrange(2), rng.randrange(16), rng.randrange(2),
         int(rng.random() < 0.25), rng.randrange(16), lss_n, wm,
         int(rng.random() < 0.85)] + [rng.randrange(2) for _ in range(4)]
    return ' '.join('%x' % x for x in v)


def gen(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        print(stim_line(rng))


def sweep(seed):
    """Every instruction at every slice position, several operand sets each."""
    rng = random.Random(seed)
    for i in range(512):
        for pos in ('LSS', 'IS', 'MSS'):
            for _ in range(8):
                print(stim_line(rng, i, pos))


def compare(want, got, keys, tag, n):
    bad = 0
    for k in keys:
        en = MASKED.get(k)
        if en is not None and not want[en]:
            continue
        if want[k] != got[k]:
            if bad < 1:
                print('%s cycle %d: %s want %x got %x' % (tag, n, k, want[k], got[k]))
            bad += 1
    return bad


def check(stim_path, trace_path, runner, keys, tag):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    want = runner(stim)
    mism = 0
    for n, (w, t) in enumerate(zip(want, trace)):
        got = dict(zip(keys, [int(x, 16) for x in t.split()]))
        if compare(w, got, keys, tag, n):
            mism += 1
            if mism <= 10:
                print('  stim: %s' % stim[n].strip())
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), mism))
    return 1 if mism else 0


# ------------------------------------------------------------------ cascade
N = 4
POS = ('LSS', 'IS', 'IS', 'MSS')
CSTIM = ('I', 'IEN_n', 'A', 'B', 'EA', 'DA', 'OEB_n', 'DB_in', 'CN', 'OEY_n', 'Y_in',
         'Zext', 'SIO0_ext', 'SIO15_ext', 'QIO0_ext', 'QIO15_ext', 'LINK', 'CNZ')
CTRACE = ('Y', 'CN16', 'N', 'OVR', 'Z', 'WRITE', 'G_n', 'P_n',
          'SIO0', 'SIO15', 'QIO0', 'QIO15', 'Q', 'SC') + tuple('RAM%d' % k for k in range(16))


def link(a_out, a_oe, b_out, b_oe):
    """A two-ended shift line between slices. Undriven reads HIGH (TTL)."""
    if a_oe and b_oe:
        raise RuntimeError('shift line driven from both ends')
    return a_out if a_oe else (b_out if b_oe else 1)


def cascade_cycle(sl, p):
    """One cycle of the four-slice array. Returns (trace dict, new slices).
    WE_n of every slice is the WRITE output of the LSS."""
    nib = lambda v, k: (v >> (4 * k)) & M
    o = [None] * N
    nx = [None] * N
    z = p['Zext']
    # The links have no true loops; iterate to the fixed point.
    prev = None
    sio0_in = [1] * N; sio3_in = [1] * N; qio0_in = [1] * N; qio3_in = [1] * N
    cn = [p['CN']] + [0] * N
    we_n = 1
    for _ in range(4 * N + 8):
        cn[0] = z if p['CNZ'] else p['CN']
        for k in range(N):
            q = dict(I=p['I'], IEN_n=p['IEN_n'], A=p['A'], B=p['B'], WE_n=we_n,
                     EA=p['EA'], DA=nib(p['DA'], k), OEB_n=p['OEB_n'],
                     DB_in=nib(p['DB_in'], k), CN=cn[k], OEY_n=p['OEY_n'],
                     Y_in=nib(p['Y_in'], k), Z_in=z,
                     SIO0_in=sio0_in[k], SIO3_in=sio3_in[k],
                     QIO0_in=qio0_in[k], QIO3_in=qio3_in[k])
            o[k], nx[k] = slice_eval(sl[k], q, POS[k])
        for k in range(N):
            cn[k + 1] = o[k]['CN4']
        for k in range(N - 1):
            v = link(o[k]['SIO3_out'], o[k]['SIO3_oe'], o[k + 1]['SIO0_out'], o[k + 1]['SIO0_oe'])
            sio3_in[k], sio0_in[k + 1] = v, v
            v = link(o[k]['QIO3_out'], o[k]['QIO3_oe'], o[k + 1]['QIO0_out'], o[k + 1]['QIO0_oe'])
            qio3_in[k], qio0_in[k + 1] = v, v
        lo, hi = o[0], o[N - 1]
        lk = p['LINK']
        l0, l1 = lk & 1, lk >> 1
        sio0_in[0] = hi['QIO3_out'] if l0 and hi['QIO3_oe'] else p['SIO0_ext']
        qio3_in[N - 1] = lo['SIO0_out'] if l0 and lo['SIO0_oe'] else p['QIO15_ext']
        qio0_in[0] = hi['SIO3_out'] if l1 and hi['SIO3_oe'] else p['QIO0_ext']
        sio3_in[N - 1] = lo['QIO0_out'] if l1 and lo['QIO0_oe'] else p['SIO15_ext']
        z = p['Zext']
        for k in range(N):
            z &= o[k]['Z_out']
        we_n = o[0]['WRITE_MSS_out']
        key = (tuple(cn), tuple(sio0_in), tuple(sio3_in), tuple(qio0_in), tuple(qio3_in),
               z, we_n, tuple(sorted((k2, v) for k2, v in o[0].items())))
        if key == prev:
            break
        prev = key
    else:
        raise RuntimeError('cascade does not settle')

    def pinv(k, nm):          # value on an end line
        return o[k][nm + '_out'] if o[k][nm + '_oe'] else {
            'SIO0': sio0_in[0], 'QIO0': qio0_in[0], 'SIO3': sio3_in[N - 1],
            'QIO3': qio3_in[N - 1]}[nm]

    t = {}
    t['Y'] = sum((o[k]['Y_out'] if o[k]['Y_oe'] else nib(p['Y_in'], k)) << (4 * k)
                 for k in range(N))
    t['CN16'] = o[N - 1]['CN4']
    t['N'] = o[N - 1]['G_n_N']
    t['OVR'] = o[N - 1]['P_n_OVR']
    t['Z'] = z
    t['WRITE'] = we_n
    t['G_n'] = sum(o[k]['G_n_N'] << k for k in range(N - 1))
    t['P_n'] = sum(o[k]['P_n_OVR'] << k for k in range(N - 1))
    t['SIO0'] = pinv(0, 'SIO0')
    t['QIO0'] = pinv(0, 'QIO0')
    t['SIO15'] = pinv(N - 1, 'SIO3')
    t['QIO15'] = pinv(N - 1, 'QIO3')
    t['Q'] = sum(nx[k].q << (4 * k) for k in range(N))
    t['SC'] = nx[N - 1].sc
    for w in range(16):
        t['RAM%d' % w] = sum(nx[k].ram[w] << (4 * k) for k in range(N))
    return t, nx


def run_cascade(lines):
    sl = [Slice() for _ in range(N)]
    rows = []
    for ln in lines:
        p = dict(zip(CSTIM, [int(x, 16) for x in ln.split()]))
        t, sl = cascade_cycle(sl, p)
        rows.append(t)
    return rows


# ------------------------------------------------------------------ microprograms
# 16-bit programs on the array, written as cascade stimulus. Register use:
# RAM1 = operand X (multiplicand / divisor), RAM2 = accumulator.
def cline(I=0, A=0, B=0, EA=0, DA=0, OEB_n=0, CN=0, OEY_n=0, IEN_n=0, LINK=3, Zext=1, CNZ=0,
          SIO0=1, SIO15=1, QIO0=1, QIO15=1):
    v = [I, IEN_n, A, B, EA, DA, OEB_n, 0, CN, OEY_n, 0, Zext, SIO0, SIO15, QIO0, QIO15, LINK, CNZ]
    return ' '.join('%x' % x for x in v)


def i_of(dst, fn, i0):
    return (dst << 5) | (fn << 1) | i0


def load_reg(b, value):
    """RAM[b] = DA (R = DA, F = R + Cn, F -> Y, Table 3 row F)."""
    return cline(i_of(0xF, 0x6, 1), B=b, EA=1, DA=value)


def load_q(value):
    """Q = DA (F = R + Cn, F -> Q, Table 3 row 6; RAM not written)."""
    return [cline(i_of(0x6, 0x6, 1), EA=1, DA=value)]


def prog_mul(x, y, signed):
    """acc:Q = X * Y. Q = multiplier, RAM1 = multiplicand, RAM2 = acc."""
    p = [load_reg(1, x), load_reg(2, 0)] + load_q(y)
    for k in range(16):
        sf = 0x0 if not signed else (0x6 if k == 15 else 0x2)
        # The last step subtracts with S - R - 1 + Cn, so Cn must follow Z.
        p.append(cline(sf << 5, A=1, B=2, CNZ=int(sf == 0x6)))
    return p


def prog_div(dh, dl, x):
    """Two's complement divide of acc:Q by RAM1, after the Am29203 special
    functions: one A (first divide op), fifteen C, one E (correction)."""
    p = [load_reg(1, x), load_reg(2, dh)] + load_q(dl)
    p.append(cline(0xA << 5, A=1, B=2))
    for _ in range(15):
        p.append(cline(0xC << 5, A=1, B=2, CNZ=1))
    p.append(cline(0xE << 5, A=1, B=2, CNZ=1))
    return p


def run_prog(lines, sl=None):
    sl = [Slice() for _ in range(N)] if sl is None else sl
    t = None
    for ln in lines:
        p = dict(zip(CSTIM, [int(x, 16) for x in ln.split()]))
        t, sl = cascade_cycle(sl, p)
    return t, sl


def prog_inc(x, cn):
    """RAM2 = X + 1 + Cn (special function 4)."""
    return [load_reg(2, x), cline(0x4 << 5, B=2, CN=cn)]


def prog_sm(x):
    """RAM2 = X converted between sign/magnitude and two's complement
    (special function 5; Z = sign from the MSS, Cn = Z)."""
    return [load_reg(2, x), cline(0x5 << 5, B=2, CNZ=1)]


def prog_norm(x, double):
    """Normalize Q (single length, special 8: RAM2 counts the shifts) or
    RAM2:Q (double length, special A). Each step is tested on the outputs of
    its own cycle, as a microprogram would: once Cn+4 (sign != next bit) or Z
    (all zero) is HIGH the step is repeated with IEN HIGH, which holds Q and
    blocks the RAM write."""
    if double:
        lines = [load_reg(2, x >> 16)] + load_q(x & 0xFFFF)
        step = dict(I=0xA << 5, B=2, LINK=1, QIO0=0)    # zeros into Q0
    else:
        lines = [load_reg(2, 0)] + load_q(x)
        step = dict(I=0x8 << 5, B=2, CN=1, LINK=0, QIO0=0)
    _, sl = run_prog(lines)
    for _ in range(40):
        ln = cline(**step)
        t, nsl = cascade_cycle(sl, dict(zip(CSTIM, [int(v, 16) for v in ln.split()])))
        if t['CN16'] or t['Z']:
            lines.append(cline(IEN_n=1, **step))
            return lines
        lines.append(ln)
        sl = nsl
    raise RuntimeError('normalize did not stop')


def prog_bcd(sf, x, y, cn):
    """RAM2 = BCD function sf (B, D, F) of R = RAM1 = BCD x, S = RAM2 = BCD y."""
    return [load_reg(1, int('%d' % x, 16)), load_reg(2, int('%d' % y, 16)),
            cline(sf << 5, A=1, B=2, CN=cn)]


def prog_bcd2bin(x):
    """Q = binary value of the four BCD digits x: shift RAM2:Q right once
    (Table 3 code 3, F = S), then 15 times special 1 (correct the digits,
    then shift). RAM2 LSB -> Q MSB through LINK bit 0; zeros in at the top."""
    p = [load_reg(2, x)] + load_q(0)
    p.append(cline(i_of(0x3, 0x4, 0), B=2, LINK=1, SIO15=0))
    p += [cline(0x1 << 5, B=2, LINK=1, SIO15=0) for _ in range(15)]
    return p


def prog_bin2bcd(x):
    """RAM2 = BCD of x < 10000: 16 times special 9 (correct the digits, then
    shift RAM2:Q left). Q MSB -> RAM2 LSB through LINK bit 0."""
    return [load_reg(2, 0)] + load_q(x) + \
        [cline(0x9 << 5, B=2, LINK=1, QIO0=0) for _ in range(16)]


def prog_bcd_half(x):
    """RAM2 = BCD x / 2: logical shift right (Table 3 code 1), then special 7."""
    return [load_reg(2, x), cline(i_of(0x1, 0x4, 0), B=2, SIO15=0), cline(0x7 << 5, B=2)]


def cgen(cycles, seed):
    """Random array cycles, with microprograms mixed in."""
    rng = random.Random(seed)
    n = 0
    while n < cycles:
        if rng.random() < 0.01:
            x, y = rng.randrange(1 << 16), rng.randrange(1 << 16)
            prog = rng.choice([
                prog_mul(x, y, False), prog_mul(x, y, True),
                prog_div(rng.randrange(1 << 16), y, x | 1),
                prog_inc(x, y & 1), prog_sm(x),
                prog_norm(x >> rng.randrange(16), False),
                prog_norm(((x << 16) | y) >> rng.randrange(32), True),
                prog_bcd(rng.choice([0xB, 0xD, 0xF]), x % 10000, y % 10000, x & 1),
                prog_bcd2bin(int('%d' % (x % 10000), 16)), prog_bin2bcd(x % 10000),
                prog_bcd_half(int('%d' % (y % 10000), 16))])
            for ln in prog:
                print(ln)
            n += len(prog)
            continue
        v = [rand_i(rng), int(rng.random() < 0.15), rng.randrange(16), rng.randrange(16),
             rng.randrange(2), rng.randrange(1 << 16), rng.randrange(2), rng.randrange(1 << 16),
             rng.randrange(2), int(rng.random() < 0.25), rng.randrange(1 << 16),
             int(rng.random() < 0.85)] + [rng.randrange(2) for _ in range(4)] + [rng.randrange(4), 0]
        print(' '.join('%x' % x for x in v))
        n += 1


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def selftest():
    errs = 0
    # 1. Tables 2/4 (integer F) agree with Table 5 (Gi/Pi look-ahead):
    #    F = half-sum ^ carries, and Cn+4 = the integer carry.
    forms = {}
    for fn in range(1, 8):
        forms['fn%x' % fn] = lambda z, lss, fn=fn: (TABLE2[fn], GP_FN[fn])
    for sf in TABLE4:
        if isinstance(sf, tuple) or TABLE4[sf]['alu'][0].startswith(('BCD', 'BIN')):
            continue                     # BCD rows are checked below
        forms['sf%x' % sf] = lambda z, lss, sf=sf: (
            ('S+14+C' if lss else 'S+15+C') if sf == 3 else
            TABLE4[sf]['alu'][z] if (sf != 4 or lss) else 'S+C', gp_special(sf, z, lss))
    # Each formula rewritten as an unsigned addition (A + B + C), whose bit 4
    # is the carry out.
    addform = {'S-R-1+C': 'S+(15-R)+C', 'R-S-1+C': 'R+(15-S)+C', '~S+C': '(15-S)+C',
               '~R+C': '(15-R)+C'}
    for name, form in forms.items():
        for z in (0, 1):
            for lss in (0, 1):
                alu, (ge, pe) = form(z, lss)
                for r in range(16):
                    for s in range(16):
                        for c in (0, 1):
                            g, p = ev_bits(ge, r, s), ev_bits(pe, r, s)
                            if g & ~p & M:
                                errs += 1; print('selftest: %s G not in P' % name); continue
                            f, _ = ev_alu(alu, r, s, c)
                            v = eval(addform.get(alu, alu), {}, {'R': r, 'S': s, 'C': c})
                            carry = [c]
                            for i in range(4):
                                carry.append(bit(g, i) | (bit(p, i) & carry[i]))
                            fl = sum(((bit(p, i) & NOT(bit(g, i))) ^ carry[i]) << i for i in range(4))
                            _, _, _, cn4 = lookahead(g, p, c)
                            if not (f == fl == v & M and cn4 == carry[4] == v >> 4):
                                errs += 1
                                if errs < 5:
                                    print('selftest: %s z=%d lss=%d r=%x s=%x c=%d' % (name, z, lss, r, s, c))
    # 1b. BCD digit functions against decimal arithmetic, valid digits only.
    for r in range(10):
        for s in range(10):
            for c in (0, 1):
                g, p = dec_gp(r, s)
                if BCDADD(r, s, c) != (r + s + c) % 10 or (g | (p & c)) != int(r + s + c >= 10):
                    errs += 1; print('selftest: BCD add %d+%d+%d' % (r, s, c))
                if BCDSUB(r, s, c) != (r - s - 1 + c) % 10:
                    errs += 1; print('selftest: BCD sub %d-%d-1+%d' % (r, s, c))
    # 2. Microprograms on the 16-bit array.
    rng = random.Random(7)
    cases = [(0, 0), (1, 1), (0xFFFF, 0xFFFF), (0x8000, 0x8000), (0x7FFF, 0x8000)]
    cases += [(rng.randrange(1 << 16), rng.randrange(1 << 16)) for _ in range(150)]
    for x, y in cases:
        t, sl = run_prog(prog_mul(x, y, False))
        got = (t['RAM2'] << 16) | t['Q']
        if got != x * y:
            errs += 1; print('selftest: unsigned %04x*%04x = %08x, got %08x' % (x, y, x * y, got))
        t, sl = run_prog(prog_mul(x, y, True))
        got = (t['RAM2'] << 16) | t['Q']
        want = (s16(x) * s16(y)) & 0xFFFFFFFF
        if got != want:
            errs += 1; print('selftest: signed %04x*%04x = %08x, got %08x' % (x, y, want, got))
    # Divide: the datasheet functions stop before AMD's final fix-up, so the
    # test is the non-restoring identity n = (Q | 1) * D + A with |A| < |D|.
    nd = 0
    while nd < 300:
        d = rng.randrange(1, 1 << 16)
        n = rng.randrange(-(1 << 31), 1 << 31)
        D = s16(d)
        if abs(n) >= abs(D) << 15:
            continue
        nd += 1
        nn = n & 0xFFFFFFFF
        t, _ = run_prog(prog_div(nn >> 16, nn & 0xFFFF, d))
        Q, A = s16(t['Q'] | 1), s16(t['RAM2'])
        if n != Q * D + A or abs(A) >= abs(D):
            errs += 1; print('selftest: divide %d / %d -> Q %d A %d' % (n, D, Q, A))
    for _ in range(200):
        x, c = rng.randrange(1 << 16), rng.randrange(2)
        t, _ = run_prog(prog_inc(x, c))
        if t['RAM2'] != (x + 1 + c) & 0xFFFF:
            errs += 1; print('selftest: increment %04x+1+%d -> %04x' % (x, c, t['RAM2']))
        if x != 0x8000:
            want = x if x < 0x8000 else 0x8000 | ((-x) & 0x7FFF)
            t, _ = run_prog(prog_sm(x))
            if t['RAM2'] != want:
                errs += 1; print('selftest: sign/magnitude %04x -> %04x, want %04x' % (x, t['RAM2'], want))
            t, _ = run_prog(prog_sm(want))
            if t['RAM2'] != x:
                errs += 1; print('selftest: sign/magnitude back %04x -> %04x' % (want, t['RAM2']))
    for double, w in ((False, 16), (True, 32)):
        top = (1 << w) - 1
        for _ in range(200):
            x = rng.randrange(1 << w) >> rng.randrange(w)
            if rng.random() < 0.3:
                x = top ^ x                          # negative numbers
            lines = prog_norm(x, double)
            t, _ = run_prog(lines)
            v, k = x, 0
            while v and v != top and bit(v, w - 1) == bit(v, w - 2):
                v, k = (v << 1) & top, k + 1
            if v == top:                             # -1 shifts down to 100..0
                v, k = 1 << (w - 1), w - 1
            got = ((t['RAM2'] << 16) | t['Q']) if double else t['Q']
            if got != v or (not double and t['RAM2'] != k):
                errs += 1
                print('selftest: normalize%s %x -> %x (%d), want %x (%d)' % (
                    ' double' if double else '', x, got, t['RAM2'], v, k))
    # Am29203 functions on the 16-bit array.
    def bcd(v):
        return int('%d' % v, 16)
    for _ in range(300):
        x, y, c = rng.randrange(10000), rng.randrange(10000), rng.randrange(2)
        t, _ = run_prog(prog_bcd(0xB, x, y, c))
        if t['RAM2'] != bcd((x + y + c) % 10000) or t['CN16'] != int(x + y + c >= 10000):
            errs += 1; print('selftest: BCD add %d+%d+%d -> %04x %d' % (x, y, c, t['RAM2'], t['CN16']))
        t, _ = run_prog(prog_bcd(0xD, x, y, c))
        if t['RAM2'] != bcd((x - y - 1 + c) % 10000) or t['CN16'] != int(x - y - 1 + c >= 0):
            errs += 1; print('selftest: BCD R-S %d-%d -> %04x %d' % (x, y, t['RAM2'], t['CN16']))
        t, _ = run_prog(prog_bcd(0xF, x, y, c))
        if t['RAM2'] != bcd((y - x - 1 + c) % 10000) or t['CN16'] != int(y - x - 1 + c >= 0):
            errs += 1; print('selftest: BCD S-R %d-%d -> %04x %d' % (y, x, t['RAM2'], t['CN16']))
        t, _ = run_prog(prog_bcd2bin(bcd(x)))
        if t['Q'] != x:
            errs += 1; print('selftest: BCD to binary %d -> %d' % (x, t['Q']))
        t, _ = run_prog(prog_bin2bcd(x))
        if t['RAM2'] != bcd(x):
            errs += 1; print('selftest: binary to BCD %d -> %04x' % (x, t['RAM2']))
        t, _ = run_prog(prog_bcd_half(bcd(x)))
        if t['RAM2'] != bcd(x // 2):
            errs += 1; print('selftest: BCD /2 %d -> %04x' % (x, t['RAM2']))
        v = rng.randrange(1 << 16)
        t, _ = run_prog([load_reg(2, v), cline(0x3 << 5, B=2, CN=c)])
        if t['RAM2'] != (v - 2 + c) & 0xFFFF:
            errs += 1; print('selftest: decrement %04x-2+%d -> %04x' % (v, c, t['RAM2']))
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3])); return 0
    if cmd == 'sweep':
        sweep(int(argv[2])); return 0
    if cmd == 'check':
        return check(argv[2], argv[3], run_slice, TRACE, 'am29203')
    if cmd == 'cgen':
        cgen(int(argv[2]), int(argv[3])); return 0
    if cmd == 'ccheck':
        return check(argv[2], argv[3], run_cascade, CTRACE, 'am29203 cascade')
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
