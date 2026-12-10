#!/usr/bin/env python3
"""Reference model of the Am2960 error detection and correction unit.

Written from the word-level parts of the datasheet
(docs/Am2960-2960A_1985-databook.pdf), independently of the RTL, which
follows the per-slice "Functional Equations":

  * Tables IV, X and XII (check bit encode charts, 16/32/64 bits) as data;
  * the syndrome decode derived from them (zero = no error, a data bit's
    column = that bit, a single check bit = that check bit, any other even
    weight = two errors, odd weight = three or more), cross-checked in the
    selftest against Table V (16 bits, transcribed whole), the numbered cells
    of Table XIII (64 bits) and the worked examples in the text;
  * Tables II and III (modes), the pin descriptions and the 32/64-bit text
    for what each configuration presents at its outputs.

The single-chip test runs a 16-bit Am2960 pin by pin. The cascade tests run
the 32-bit (Figure 8) and 64-bit (Figure 10) configurations as words: the
model knows only the code, not how the slices share it.

Usage:
    am2960_model.py selftest
    am2960_model.py gen CYCLES SEED > stim.txt         (one chip, 16 bits)
    am2960_model.py check stim.txt trace.txt [clk]
    am2960_model.py cgen WIDTH CYCLES SEED > stim.txt  (WIDTH 32 or 64)
    am2960_model.py ccheck WIDTH stim.txt trace.txt [clk]

  clk: check ../Am2960_CLK, which has no between-phases moment (see Chip.step).

Single-chip stimulus (hex):
    DATA CB LE_IN LE_OUT LE_DIAG GENERATE_n CORRECT PASS DIAG_MODE CODE_ID
    OE_BYTE0_n OE_BYTE1_n OE_SC_n
Single-chip trace (hex):
    DATA_out DATA_oe0 DATA_oe1 SC SC_oe ERROR_n MULT_n DIL CL DL
Cascade stimulus (hex):
    DATA MEMCB LE_IN LE_OUT LE_DIAG GENERATE_n CORRECT PASS DIAG_MODE INTERNAL FB
  MEMCB is the check bits from memory (CX C0 C1 C2 C4 C8 C16 [C32], bit 0
  first). FB HIGH puts the syndromes back on the CB lines (correct phase)
  and turns the memory check-bit drivers off. Each slice's DATA byte pair
  also loads its own Diagnostic Latch (Tables IX and XIV).
Cascade trace (hex):
    32: SYN ERROR_n MULT_n DOL DIL CMEM
    64: SYN MULT_n[3:0] DOL DIL CMEM
"""
import random
import sys

CHECK_NAMES = ('CX', 'C0', 'C1', 'C2', 'C4', 'C8', 'C16', 'C32')
ODD = {'C1', 'C2'}                                   # XNOR rows

# Table IV: 16-bit code.
ENC16 = {
    'CX': (1, 2, 3, 5, 8, 9, 11, 14),
    'C0': (0, 1, 2, 4, 6, 8, 10, 12),
    'C1': (0, 3, 4, 7, 9, 10, 13, 15),
    'C2': (0, 1, 5, 6, 7, 11, 12, 13),
    'C4': (2, 3, 4, 5, 6, 7, 14, 15),
    'C8': (8, 9, 10, 11, 12, 13, 14, 15),
}
# Table X: 32-bit code.
ENC32 = {
    'CX':  (0, 4, 6, 7, 8, 9, 11, 14, 17, 18, 19, 21, 26, 28, 29, 31),
    'C0':  (0, 1, 2, 4, 6, 8, 10, 12, 16, 17, 18, 20, 22, 24, 26, 28),
    'C1':  (0, 3, 4, 7, 9, 10, 13, 15, 16, 19, 20, 23, 25, 26, 29, 31),
    'C2':  (0, 1, 5, 6, 7, 11, 12, 13, 16, 17, 21, 22, 23, 27, 28, 29),
    'C4':  (2, 3, 4, 5, 6, 7, 14, 15, 18, 19, 20, 21, 22, 23, 30, 31),
    'C8':  tuple(range(8, 16)) + tuple(range(24, 32)),
    'C16': tuple(range(0, 8)) + tuple(range(24, 32)),
}
# Table XII: 64-bit code.
ENC64 = {
    'CX':  (1, 2, 3, 5, 8, 9, 11, 14, 17, 18, 19, 21, 24, 25, 27, 30,
            32, 36, 38, 39, 42, 44, 45, 47, 48, 52, 54, 55, 58, 60, 61, 63),
    'C0':  (0, 1, 2, 4, 6, 8, 10, 12, 16, 17, 18, 20, 22, 24, 26, 28,
            32, 33, 34, 36, 38, 40, 42, 44, 48, 49, 50, 52, 54, 56, 58, 60),
    'C1':  (0, 3, 4, 7, 9, 10, 13, 15, 16, 19, 20, 23, 25, 26, 29, 31,
            32, 35, 36, 39, 41, 42, 45, 47, 48, 51, 52, 55, 57, 58, 61, 63),
    'C2':  (0, 1, 5, 6, 7, 11, 12, 13, 16, 17, 21, 22, 23, 27, 28, 29,
            32, 33, 37, 38, 39, 43, 44, 45, 48, 49, 53, 54, 55, 59, 60, 61),
    'C4':  (2, 3, 4, 5, 6, 7, 14, 15, 18, 19, 20, 21, 22, 23, 30, 31,
            34, 35, 36, 37, 38, 39, 46, 47, 50, 51, 52, 53, 54, 55, 62, 63),
    'C8':  tuple(range(8, 16)) + tuple(range(24, 32)) + tuple(range(40, 48)) + tuple(range(56, 64)),
    'C16': tuple(range(0, 8)) + tuple(range(24, 32)) + tuple(range(32, 40)) + tuple(range(56, 64)),
    'C32': tuple(range(0, 8)) + tuple(range(24, 32)) + tuple(range(40, 48)) + tuple(range(48, 56)),
}
ENC = {16: ENC16, 32: ENC32, 64: ENC64}


def nchk(w):
    return len(ENC[w])


def encode(w, d):
    """Check bits for data word d: bit k = CHECK_NAMES[k]."""
    out = 0
    for k in range(nchk(w)):
        name = CHECK_NAMES[k]
        p = 0
        for b in ENC[w][name]:
            p ^= (d >> b) & 1
        if name in ODD:
            p ^= 1
        out |= p << k
    return out


def column(w, bit):
    return sum(1 << k for k in range(nchk(w)) if bit in ENC[w][CHECK_NAMES[k]])


def decode(w, syn):
    """('none',) ('data', bit) ('check', k) ('T',) or ('M',)."""
    if syn == 0:
        return ('none',)
    for b in range(w):
        if column(w, b) == syn:
            return ('data', b)
    if syn & (syn - 1) == 0:
        return ('check', syn.bit_length() - 1)
    return ('T',) if bin(syn).count('1') % 2 == 0 else ('M',)


# Table V, as printed: rows SX S0 S1, columns S8 S4 S2 (S8 changes fastest).
TABLE_V = [
    '*  C8 C4 T  C2 T  T  M',
    'C1 T  T  15 T  13 7  T',
    'C0 T  T  M  T  12 6  T',
    'T  10 4  T  0  T  T  M',
    'CX T  T  14 T  11 5  T',
    'T  9  3  T  M  T  T  M',
    'T  8  2  T  1  T  T  M',
    'M  T  T  M  T  M  M  T',
]
# Table XIII, numbered cells only: (SX S0 S1 S2 row, S32 + 2 S16 + 4 S8 + 8 S4
# column) -> entry.
TABLE_XIII = {
    0: {1: 'C32', 2: 'C16', 4: 'C8', 8: 'C4', 13: 46, 14: 62},
    1: {0: 'C2', 5: 43, 6: 59, 9: 53, 10: 37},
    2: {0: 'C1', 5: 41, 6: 57, 9: 51, 10: 35, 12: 15, 15: 31},
    3: {4: 13, 7: 29, 8: 23, 11: 7},
    4: {0: 'C0', 5: 40, 6: 56, 9: 50, 10: 34},
    5: {1: 49, 2: 33, 4: 12, 7: 28, 8: 22, 11: 6},
    6: {4: 10, 7: 26, 8: 20, 11: 4},
    7: {0: 16, 3: 0},
    8: {0: 'CX', 12: 14, 15: 30},
    9: {4: 11, 7: 27, 8: 21, 11: 5},
    10: {4: 9, 7: 25, 8: 19, 11: 3, 13: 47, 14: 63},
    11: {5: 45, 6: 61, 9: 55, 10: 39},
    12: {4: 8, 7: 24, 8: 18, 11: 2},
    13: {0: 17, 3: 1, 5: 44, 6: 60, 9: 54, 10: 38},
    14: {5: 42, 6: 58, 9: 52, 10: 36},
    15: {1: 48, 2: 32},
}


def cell_name(dec):
    if dec[0] == 'none':
        return '*'
    if dec[0] == 'data':
        return str(dec[1])
    if dec[0] == 'check':
        return CHECK_NAMES[dec[1]]
    return dec[0]


def selftest():
    errs = 0

    def bad(msg):
        nonlocal errs
        errs += 1
        print('selftest: ' + msg)

    # Every chart: each data bit in an odd number of check bits, all columns
    # distinct and none a single check bit (so single errors are correctable).
    for w in (16, 32, 64):
        cols = [column(w, b) for b in range(w)]
        if len(set(cols)) != w:
            bad('%d-bit chart: repeated column' % w)
        for b, c in enumerate(cols):
            if bin(c).count('1') % 2 == 0 or bin(c).count('1') == 1:
                bad('%d-bit chart: bit %d column %x' % (w, b, c))
        # Gross errors: all 0s and all 1s are not code words.
        top = (1 << w) - 1
        for d, cb in ((0, 0), (top, (1 << nchk(w)) - 1)):
            if encode(w, d) == cb:
                bad('%d-bit chart: all-%d is a code word' % (w, d & 1))
    # Table V.
    for r, line in enumerate(TABLE_V):
        for c, want in enumerate(line.split()):
            s8, s4, s2 = c & 1, (c >> 1) & 1, (c >> 2) & 1
            sx, s0, s1 = r >> 2, (r >> 1) & 1, r & 1
            syn = sx | s0 << 1 | s1 << 2 | s2 << 3 | s4 << 4 | s8 << 5
            got = cell_name(decode(16, syn))
            if got != want:
                bad('Table V row %d col %d: printed %s, derived %s' % (r, c, want, got))
    # Table XIII numbered cells.
    for r, cells in TABLE_XIII.items():
        for c, want in cells.items():
            sx, s0, s1, s2 = r >> 3, (r >> 2) & 1, (r >> 1) & 1, r & 1
            s32, s16, s8, s4 = c & 1, (c >> 1) & 1, (c >> 2) & 1, c >> 3
            syn = sx | s0 << 1 | s1 << 2 | s2 << 3 | s4 << 4 | s8 << 5 | s16 << 6 | s32 << 7
            got = cell_name(decode(64, syn))
            if got != str(want):
                bad('Table XIII row %d col %d: printed %s, derived %s' % (r, c, want, got))
    # Worked examples from the text.
    if decode(32, 0b1100100) != ('data', 25):       # SX..S16 = 0010011 -> 25
        bad('32-bit example: %s' % (decode(32, 0b1100100),))
    if decode(64, 0b10100100) != ('data', 41):      # SX..S32 = 00100101 -> 41
        bad('64-bit example: %s' % (decode(64, 0b10100100),))
    # (The double-error walk-through under "Correction of Double-Bit Errors"
    # is not consistent with this code in any bit order; it is illustrative.)
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


# ---------------------------------------------------------------- one chip
class Chip:
    """A 16-bit Am2960 (CODE ID 000, directly or through the Diagnostic Latch)."""

    def __init__(self, clocked=False):
        self.clocked = clocked
        self.dil = self.cl = self.dl = 0
        self.dol = 0
        self.dol_known = 0xFFFF

    def control(self, code, gen_n, corr, pas, dm):
        if code == 1:
            assert (self.dl >> 8) & 7 == 0, 'stimulus put a CODE ID other than 000 in the DL'
            dm, corr, pas = (self.dl >> 11) & 3, (self.dl >> 13) & 1, (self.dl >> 14) & 1
        else:
            assert code == 0
        if pas:
            mode = 'pass'
        elif dm == 3:
            mode = 'init'
        elif not gen_n:
            mode = 'gen'
        else:
            mode = 'detect'
        return mode, dm, corr

    def step(self, data, cb, le_in, le_out, le_diag, gen_n, corr, pas, dm, code,
             oe0_n, oe1_n, oesc_n):
        # Phase 2: new inputs, latch enables still LOW. (The clocked part has
        # no such moment: its Diagnostic Latch output changes with LE_DIAG.)
        mode, _, _ = self.control(code, gen_n, corr, pas, dm)
        if mode == 'init' and not self.clocked:
            self.dil = 0
        # Phase 3: latch enables applied.
        if le_diag:
            self.dl = data
        mode, dmx, corrx = self.control(code, gen_n, corr, pas, dm)
        if mode == 'init':
            self.dil = 0
        elif le_in:
            self.dil = data
        if le_in:
            self.cl = cb
        o = {}
        syn = None
        if mode == 'pass':
            sc = self.cl & 0x3F
        elif mode == 'init':
            sc = encode(16, 0)
        elif mode == 'gen':
            sc = (self.dl & 0x3F) if dmx == 1 else encode(16, self.dil)
        else:
            ref = (self.dl & 0x3F) if dmx == 2 else (self.cl & 0x3F)
            syn = encode(16, self.dil) ^ ref
            sc = syn
        o['SC'] = 0x40 | sc                          # SC6 is HIGH in CODE ID 000
        o['SC_oe'] = 1 - oesc_n
        dec = decode(16, syn) if syn is not None else None
        o['ERROR_n'] = 0 if (dec and dec[0] != 'none') else 1
        o['MULT_n'] = 0 if (dec and dec[0] in ('T', 'M')) else 1
        if le_out:
            if mode == 'init':
                self.dol, self.dol_known = 0, 0xFFFF
            elif mode == 'gen':
                self.dol_known = 0                    # unspecified
            elif mode == 'pass' or not corrx:
                self.dol, self.dol_known = self.dil, 0xFFFF
            elif dec[0] in ('T', 'M'):
                self.dol_known = 0                    # unspecified
            elif dec[0] == 'data':
                self.dol, self.dol_known = self.dil ^ (1 << dec[1]), 0xFFFF
            else:
                self.dol, self.dol_known = self.dil, 0xFFFF
        o['DATA_out'] = self.dol
        o['DATA_oe0'], o['DATA_oe1'] = 1 - oe0_n, 1 - oe1_n
        o['DIL'], o['CL'], o['DL'] = self.dil, self.cl, self.dl
        return o


KEYS1 = ('DATA_out', 'DATA_oe0', 'DATA_oe1', 'SC', 'SC_oe', 'ERROR_n', 'MULT_n', 'DIL', 'CL', 'DL')


def gen1(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        d = rng.randrange(1 << 16)
        cb = encode(16, d)
        for _ in range(rng.choice([0, 0, 1, 1, 1, 2, 3])):
            k = rng.randrange(22)
            if k < 16:
                d ^= 1 << k
            else:
                cb ^= 1 << (k - 16)
        if rng.random() < 0.15:
            cb = rng.randrange(64)
        cb |= rng.randrange(2) << 6
        le_diag = int(rng.random() < 0.15)
        if le_diag:
            d &= ~0x0700                               # DL CODE ID stays 000
            if rng.random() < 0.7:
                d &= ~0x4000                           # PASS THRU rarely
            if rng.random() < 0.6:
                d &= ~0x1800                           # mostly DIAG MODE 00
        dm = rng.choice([0, 0, 0, 0, 1, 2, 3])
        print('%x %x %x %x %x %x %x %x %x %x %x %x %x' % (
            d, cb, int(rng.random() < 0.6), int(rng.random() < 0.6), le_diag,
            int(rng.random() < 0.7), int(rng.random() < 0.6), int(rng.random() < 0.08),
            dm, int(rng.random() < 0.3), rng.randrange(2), rng.randrange(2), rng.randrange(2)))


# ---------------------------------------------------------------- cascades
# Position CODE IDs (Table I).
POS_CODES = {32: (0b010, 0b011), 64: (0b100, 0b101, 0b110, 0b111)}


class Array:
    """A 32- or 64-bit Am2960 array, as words."""

    def __init__(self, w, clocked=False):
        self.clocked = clocked
        self.w, self.k = w, nchk(w)
        self.ns = w // 16
        self.dil = self.cmem = 0
        # The testbench starts each Diagnostic Latch holding its slice's code.
        self.dls = [c << 8 for c in POS_CODES[w]]
        self.dol, self.dol_known = 0, (1 << w) - 1

    def control(self, internal, gen_n, corr, pas, dm):
        if internal:
            fields = set((dl >> 11) & 0xF for dl in self.dls)
            assert len(fields) == 1, 'slices disagree on DIAG MODE / CORRECT / PASS THRU'
            for dl, c in zip(self.dls, POS_CODES[self.w]):
                assert (dl >> 8) & 7 == c, 'Diagnostic Latch holds the wrong CODE ID'
            f = fields.pop()
            dm, corr, pas = f & 3, (f >> 2) & 1, (f >> 3) & 1
        if pas:
            return 'pass', dm, corr
        if dm == 3:
            return 'init', dm, corr
        return ('gen' if not gen_n else 'detect'), dm, corr

    def dlchk(self):
        if self.w == 32:
            return self.dls[0] & 0x7F                 # Table IX: bits 0-6
        return (self.dls[0] & 0x3F) | ((self.dls[2] >> 6) & 1) << 6 | ((self.dls[3] >> 7) & 1) << 7

    def step(self, data, memcb, le_in, le_out, le_diag, gen_n, corr, pas, dm, internal, fb):
        assert not (fb and le_in), 'FB with LE_IN HIGH loops the syndromes through the latches'
        allk = (1 << self.k) - 1
        mode, _, _ = self.control(internal, gen_n, corr, pas, dm)
        if mode == 'init' and not self.clocked:
            self.dil = 0
        if le_diag:
            self.dls = [(data >> (16 * i)) & 0xFFFF for i in range(self.ns)]
        mode, dmx, corrx = self.control(internal, gen_n, corr, pas, dm)
        if mode == 'init':
            self.dil = 0
        elif le_in:
            self.dil = data
        if le_in:
            self.cmem = memcb
        inv = allk if self.w == 64 else 0             # Figure 10 notes 1 and 2
        syn = None
        if mode == 'pass':
            out = self.cmem ^ inv
        elif mode == 'init':
            out = encode(self.w, 0)
        elif mode == 'gen':
            out = (self.dlchk() ^ inv) if dmx == 1 else encode(self.w, self.dil)
        else:
            ref = self.dlchk() if dmx == 2 else self.cmem
            syn = encode(self.w, self.dil) ^ ref
            out = syn
        t = {'SYN': out}
        dec = decode(self.w, syn) if syn is not None else None
        if self.w == 32:
            t['ERROR_n'] = 0 if (dec and dec[0] != 'none') else 1
            t['MULT_n'] = 0 if (dec and dec[0] in ('T', 'M')) else 1
        else:
            # Each chip's MULT ERROR reads the syndromes on its CB lines, so it
            # means something only in the correct phase; two-error syndromes
            # may or may not set it.
            if dec is None:
                t['MULT_n'] = 0xF
            elif not fb or dec[0] == 'T':
                t['MULT_n'] = None
            else:
                t['MULT_n'] = 0 if dec[0] == 'M' else 0xF
        if le_out:
            full = (1 << self.w) - 1
            if mode == 'init':
                self.dol, self.dol_known = 0, full
            elif mode == 'gen':
                self.dol_known = 0
            elif mode == 'pass' or not corrx:
                self.dol, self.dol_known = self.dil, full
            elif dec[0] in ('T', 'M'):
                self.dol_known = 0
            else:
                fixed = self.dil ^ ((1 << dec[1]) if dec[0] == 'data' else 0)
                # Slices that correct from their CB pins need the syndromes
                # there (FB); the 32-bit upper slice uses its own.
                valid = full if fb else (0xFFFF0000 if self.w == 32 else 0)
                self.dol = (self.dol & ~valid) | (fixed & valid)
                self.dol_known = valid
        t['DOL'], t['DOL_known'] = self.dol, self.dol_known
        t['DIL'], t['CMEM'] = self.dil, self.cmem
        return t


def keys_c(w):
    if w == 32:
        return ('SYN', 'ERROR_n', 'MULT_n', 'DOL', 'DIL', 'CMEM')
    return ('SYN', 'MULT_n', 'DOL', 'DIL', 'CMEM')


def gen_c(w, cycles, seed):
    rng = random.Random(seed)
    ns, k = w // 16, nchk(w)
    ctl = 0                                            # DL control fields

    def line(d, cb, le_in, le_out, le_diag, gen_n, corr, pas, dm, internal, fb):
        print('%x %x %x %x %x %x %x %x %x %x %x' % (d, cb, le_in, le_out, le_diag, gen_n,
                                                    corr, pas, dm, internal, fb))

    def word():
        d = rng.randrange(1 << w)
        cb = encode(w, d)
        for _ in range(rng.choice([0, 1, 1, 1, 2, 2, 3, 4])):
            b = rng.randrange(w + k)
            if b < w:
                d ^= 1 << b
            else:
                cb ^= 1 << (b - w)
        return d, cb

    n = 0
    internal = 0
    while n < cycles:
        r = rng.random()
        dm = rng.choice([0, 0, 0, 0, 1, 2, 3]) if rng.random() < 0.3 else 0
        pas = int(rng.random() < 0.05)
        if r < 0.1:
            # Load the Diagnostic Latches: check bits plus control, same
            # control in every slice, each with its own position code.
            ctl = rng.choice([0, 0, 1, 2, 3]) | rng.randrange(2) << 2 | int(rng.random() < 0.1) << 3
            d = rng.randrange(1 << w)
            for i, c in enumerate(POS_CODES[w]):
                d &= ~(0x7F00 << (16 * i))
                d |= ((ctl << 3) | c) << (8 + 16 * i)
            line(d, rng.randrange(1 << k), 0, 0, 1, 1, 0, 0, 0, internal, 0)
            n += 1
            internal = int(rng.random() < 0.4)
        elif r < 0.65:
            # A read: latch word + check bits, look at the syndromes, then put
            # them back on the CB lines and latch the corrected data.
            d, cb = word()
            corr = int(rng.random() < 0.8)
            line(d, cb, 1, int(rng.random() < 0.3), 0, 1, corr, pas, dm, internal, 0)
            line(rng.randrange(1 << w), rng.randrange(1 << k), 0, 0, 0, 1, corr, pas, dm, internal, 0)
            line(rng.randrange(1 << w), rng.randrange(1 << k), 0, 1, 0, 1, corr, pas, dm, internal, 1)
            n += 3
        elif r < 0.85:
            # A write: latch a word and read the check bits.
            d = rng.randrange(1 << w)
            line(d, rng.randrange(1 << k), 1, int(rng.random() < 0.5), 0, 0,
                 rng.randrange(2), pas, dm, internal, 0)
            n += 1
        else:
            # Anything legal.
            fb = int(rng.random() < 0.4)
            le_in = 0 if fb else int(rng.random() < 0.5)
            line(rng.randrange(1 << w), rng.randrange(1 << k), le_in, rng.randrange(2), 0,
                 rng.randrange(2), rng.randrange(2), pas, dm, internal, fb)
            n += 1


# ---------------------------------------------------------------- checking
def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1


def run_check(tag, stim, trace, keys, stepper, known_mask):
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = stepper([int(x, 16) for x in s.split()])
        got = dict(zip(keys, [hexval(x) for x in tl.split()]))
        diff = []
        for k in keys:
            if want[k] is None:
                continue
            if k == known_mask[0]:
                m = want[known_mask[1]]
                if got[k] < 0 or (got[k] & m) != (want[k] & m):
                    diff.append(k)
            elif want[k] != got[k]:
                diff.append(k)
        if diff:
            bad += 1
            if bad <= 10:
                k = diff[0]
                g = got[k]
                print('%s cycle %d: %s want %x got %s   stim: %s' % (
                    tag, n, k, want[k], 'X' if g < 0 else '%x' % g, s.strip()))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def read_lines(path):
    with open(path) as fh:
        return [ln for ln in fh if ln.strip()]


def check1(stim_path, trace_path, clocked=False):
    chip = Chip(clocked)

    def stepper(v):
        o = chip.step(*v)
        o['DOL_known'] = chip.dol_known
        return o
    return run_check('am2960', read_lines(stim_path), read_lines(trace_path), KEYS1, stepper,
                     ('DATA_out', 'DOL_known'))


def check_c(w, stim_path, trace_path, clocked=False):
    arr = Array(w, clocked)
    return run_check('am2960 %d-bit' % w, read_lines(stim_path), read_lines(trace_path),
                     keys_c(w), lambda v: arr.step(*v), ('DOL', 'DOL_known'))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen1(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check1(argv[2], argv[3], argv[4:] == ['clk'])
    if cmd == 'cgen':
        gen_c(int(argv[2]), int(argv[3]), int(argv[4]))
        return 0
    if cmd == 'ccheck':
        return check_c(int(argv[2]), argv[3], argv[4], argv[5:] == ['clk'])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
