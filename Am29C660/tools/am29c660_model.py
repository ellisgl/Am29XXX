#!/usr/bin/env python3
"""Reference model of the Am29C660 cascadable 32-bit EDC.

Written from the datasheet (docs/Am29C660_1990-databook.pdf) separately
from the RTL:
  * Tables 4-1/4-2 (32/39 code) and 7-1..7-4 (64/72 code) as data;
  * a syndrome decode derived from them, checked in the selftest against
    Tables 5 and 8 (transcribed whole) and the Table 11 examples;
  * Tables 1-3 (modes) and the pin and mode descriptions for one slice;
  * the 64-bit configuration (Figure 8) checked as words.

One slice, CODE ID (after Internal Control) = id:
  00: 32/39 code, 7 check bits, SC7 HIGH.
  10: lower half of a 64/72 word: plain XOR partial check bits over data
      bits 0-31; corrects from the CB pins (the upper slice's syndrome).
  11: upper half: data bits 32-63, the odd-parity inversion, and its
      check-bit input is always the Check Bit Latch (the lower slice's SC).
  01 (from the Diagnostic Latch in Internal Control): read as 00.

Usage:
    am29c660_model.py selftest
    am29c660_model.py gen <cycles> <seed>      one slice, pin by pin
    am29c660_model.py check <stim> <trace> [clk]
    am29c660_model.py cgen <cycles> <seed>     64-bit pair (Figure 8)
    am29c660_model.py ccheck <stim> <trace>
Stimulus (hex): DATA CB LE_IN LE_OUT LE_DIAG CODE_ID DIAG_MODE CORRECT
                OE_BYTE_n OE_SC_n
Trace (hex):    DATA_out DATA_oe SC SC_oe ERROR_n MULT_n DIL CL DL
Cascade stimulus: DATA64 CBMEM LE_DIAG INTERNAL DIAG_MODE CORRECT LE_OUT
Cascade trace:    SC ERROR_n MULT_n DOL64 (upper slice's SC and flags)
"""
import random
import sys

CHECK_NAMES = ('CX', 'C0', 'C1', 'C2', 'C4', 'C8', 'C16', 'C32')
ODD = ('C1', 'C2')                                       # XNOR rows

# Tables 4-1 and 4-2: 32-bit configuration.
ENC32 = {
    'CX':  (0, 4, 6, 7, 8, 9, 11, 14, 17, 18, 19, 21, 26, 28, 29, 31),
    'C0':  (0, 1, 2, 4, 6, 8, 10, 12, 16, 17, 18, 20, 22, 24, 26, 28),
    'C1':  (0, 3, 4, 7, 9, 10, 13, 15, 16, 19, 20, 23, 25, 26, 29, 31),
    'C2':  (0, 1, 5, 6, 7, 11, 12, 13, 16, 17, 21, 22, 23, 27, 28, 29),
    'C4':  (2, 3, 4, 5, 6, 7, 14, 15, 18, 19, 20, 21, 22, 23, 30, 31),
    'C8':  tuple(range(8, 16)) + tuple(range(24, 32)),
    'C16': tuple(range(0, 8)) + tuple(range(24, 32)),
}
# Tables 7-1 .. 7-4: 64-bit configuration.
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
ENC = {32: ENC32, 64: ENC64}
INV = {w: sum(1 << k for k, n in enumerate(CHECK_NAMES[:len(ENC[w])]) if n in ODD) for w in ENC}


def parity_bits(w, d, lo, hi):
    """Plain XOR of data bits lo..hi-1 (d holds them from bit 0) per row."""
    out = 0
    for k, name in enumerate(CHECK_NAMES[:len(ENC[w])]):
        p = 0
        for b in ENC[w][name]:
            if lo <= b < hi:
                p ^= (d >> (b - lo)) & 1
        out |= p << k
    return out


def encode(w, d):
    return parity_bits(w, d, 0, w) ^ INV[w]


def column(w, bit):
    return sum(1 << k for k, n in enumerate(CHECK_NAMES[:len(ENC[w])]) if bit in ENC[w][n])


COLS = {w: {column(w, b): b for b in range(w)} for w in ENC}


def decode(w, syn):
    """('none',) ('data', bit) ('check', k) ('T',) or ('M',)."""
    if syn == 0:
        return ('none',)
    if syn in COLS[w]:
        return ('data', COLS[w][syn])
    if syn & (syn - 1) == 0:
        return ('check', syn.bit_length() - 1)
    return ('T',) if bin(syn).count('1') % 2 == 0 else ('M',)


# Table 5 (32 bits): rows SX S0 S1 S2 (S2 fastest), columns S16 + 2 S8 + 4 S4.
TABLE_5 = [
    '*  C16 C8 T  C4 T  T  30',
    'C2 T   T  27 T  5  M  T',
    'C1 T   T  25 T  3  15 T',
    'T  M   13 T  23 T  T  M',
    'C0 T   T  24 T  2  M  T',
    'T  1   12 T  22 T  T  M',
    'T  M   10 T  20 T  T  M',
    '16 T   T  M  T  M  M  T',
    'CX T   T  M  T  M  14 T',
    'T  M   11 T  21 T  T  M',
    'T  M   9  T  19 T  T  31',
    'M  T   T  29 T  7  M  T',
    'T  M   8  T  18 T  T  M',
    '17 T   T  28 T  6  M  T',
    'M  T   T  26 T  4  M  T',
    'T  0   M  T  M  T  T  M',
]
# Table 8 (64 bits): same rows, columns S32 + 2 S16 + 4 S8 + 8 S4.
TABLE_8 = [
    '*  C32 C16 T  C8 T  T  M  C4 T  T  M  T  46 62 T',
    'C2 T   T   M  T  43 59 T  T  53 37 T  M  T  T  M',
    'C1 T   T   M  T  41 57 T  T  51 35 T  15 T  T  31',
    'T  M   M   T  13 T  T  29 23 T  T  7  T  M  M  T',
    'C0 T   T   M  T  40 56 T  T  50 34 T  M  T  T  M',
    'T  49  33  T  12 T  T  28 22 T  T  6  T  M  M  T',
    'T  M   M   T  10 T  T  26 20 T  T  4  T  M  M  T',
    '16 T   T   0  T  M  M  T  T  M  M  T  M  T  T  M',
    'CX T   T   M  T  M  M  T  T  M  M  T  14 T  T  30',
    'T  M   M   T  11 T  T  27 21 T  T  5  T  M  M  T',
    'T  M   M   T  9  T  T  25 19 T  T  3  T  47 63 T',
    'M  T   T   M  T  45 61 T  T  55 39 T  M  T  T  M',
    'T  M   M   T  8  T  T  24 18 T  T  2  T  M  M  T',
    '17 T   T   1  T  44 60 T  T  54 38 T  M  T  T  M',
    'M  T   T   M  T  42 58 T  T  52 36 T  M  T  T  M',
    'T  48  32  T  M  T  T  M  M  T  T  M  T  M  M  T',
]
# Table 11: 32-bit words and their check bits, CX first.
TABLE_11 = [
    (0x55555555, '0011000'), (0xAAAAAAAA, '0011000'), (0x10C77D7F, '1101110'),
    (0x033D8540, '1110011'), (0xFFF000FE, '0101001'),
]


def cell_name(dec):
    return {'none': '*', 'T': 'T', 'M': 'M'}.get(dec[0]) or \
        (str(dec[1]) if dec[0] == 'data' else CHECK_NAMES[dec[1]])


def selftest():
    errs = []
    for w in ENC:
        n = len(ENC[w])
        cols = [column(w, b) for b in range(w)]
        if len(set(cols)) != w or any(bin(c).count('1') % 2 == 0 or bin(c).count('1') < 3 for c in cols):
            errs.append('%d-bit chart: columns not distinct odd weight >= 3' % w)
        for name in ENC[w]:
            if len(ENC[w][name]) != w // 2:
                errs.append('%d-bit %s has %d bits' % (w, name, len(ENC[w][name])))
        for d in (0, (1 << w) - 1):
            for e in range(w):
                if decode(w, encode(w, d) ^ encode(w, d ^ (1 << e))) != ('data', e):
                    errs.append('%d-bit single error %d' % (w, e))
        del n
    for r, line in enumerate(TABLE_5):
        for c, want in enumerate(line.split()):
            syn = (r >> 3) | ((r >> 2) & 1) << 1 | ((r >> 1) & 1) << 2 | (r & 1) << 3 \
                | (c & 1) << 6 | ((c >> 1) & 1) << 5 | ((c >> 2) & 1) << 4
            got = cell_name(decode(32, syn))
            if got != want:
                errs.append('Table 5 row %d col %d: printed %s, derived %s' % (r, c, want, got))
    for r, line in enumerate(TABLE_8):
        for c, want in enumerate(line.split()):
            syn = (r >> 3) | ((r >> 2) & 1) << 1 | ((r >> 1) & 1) << 2 | (r & 1) << 3 \
                | (c & 1) << 7 | ((c >> 1) & 1) << 6 | ((c >> 2) & 1) << 5 | ((c >> 3) & 1) << 4
            got = cell_name(decode(64, syn))
            if got != want:
                errs.append('Table 8 row %d col %d: printed %s, derived %s' % (r, c, want, got))
    for d, bits in TABLE_11:
        got = ''.join(str((encode(32, d) >> k) & 1) for k in range(7))
        if got != bits:
            errs.append('Table 11 %08x: printed %s, derived %s' % (d, bits, got))
    # The 64-bit word split over two slices, as the slices compute it.
    rng = random.Random(3)
    for _ in range(2000):
        d = rng.getrandbits(64)
        lo = parity_bits(64, d & 0xFFFFFFFF, 0, 32)
        hi = parity_bits(64, d >> 32, 32, 64) ^ INV[64]
        if lo ^ hi != encode(64, d):
            errs.append('64-bit split %016x' % d)
            break
    for e in errs[:20]:
        print(e)
    print('selftest: %d errors' % len(errs))
    return 1 if errs else 0


# ---------------------------------------------------------------- one slice
FIELDS = 'DATA CB LE_IN LE_OUT LE_DIAG CODE_ID DIAG_MODE CORRECT OE_BYTE_n OE_SC_n'.split()
TRACE = 'DATA_out DATA_oe SC SC_oe ERROR_n MULT_n DIL CL DL'.split()


def controls(s, dl):
    """(id, dm, corr): from the pins, or from the Diagnostic Latch (Table 6)."""
    if s['CODE_ID'] == 0b01:
        cid = (dl >> 8) & 3
        return (0 if cid == 0b01 else cid), (dl >> 10) & 3, (dl >> 12) & 1
    return s['CODE_ID'], s['DIAG_MODE'], s['CORRECT']


def mode_of(dm, corr, gen_low):
    if dm == 3:
        return 'init' if corr else 'pass'
    if gen_low:
        return 'dgen' if dm == 1 else 'gen'
    return 'ddet' if dm == 2 else 'det'


class Slice:
    def __init__(self, clocked=False):
        self.dil = self.cl = self.dl = self.dol = 0
        self.clocked = clocked
        self.prev = dict(LE_DIAG=0, LE_OUT=0, CODE_ID=0, DIAG_MODE=0, CORRECT=0)

    def step(self, s):
        # The testbench applies a line in steps: (1) close latches, (2a)
        # change DATA and CB, (2b) change the controls, (3) open latches. A
        # Diagnostic Latch open through (1)-(3) follows DATA from (2a). If
        # the controls (from the pins, or from the Diagnostic Latch in
        # Internal Control) select Initialize at (2a) or (2b), the level
        # clear empties the Data Input Latch even if the final state is not
        # Initialize. (The clocked part only acts at the edge.)
        if not self.clocked:
            dl_mid = s['DATA'] if (s['LE_DIAG'] and self.prev['LE_DIAG']) else self.dl
            for pins in (self.prev, s):
                _, dm_mid, corr_mid = controls(pins, dl_mid)
                if mode_of(dm_mid, corr_mid, False) == 'init':
                    self.dil = 0
        self.prev = s
        if s['LE_DIAG']:
            self.dl = s['DATA']
        cid, dm, corr = controls(s, self.dl)
        mode = mode_of(dm, corr, not s['LE_OUT'])
        if mode == 'init':
            self.dil = 0
        elif s['LE_IN']:
            self.dil = s['DATA']
        if s['LE_IN']:
            self.cl = s['CB']
        w = 32 if cid == 0 else 64
        if cid == 0:
            g = encode(32, self.dil)
        elif cid == 2:
            g = parity_bits(64, self.dil, 0, 32)
        else:
            g = parity_bits(64, self.dil, 32, 64) ^ INV[64]
        m = self.cl if (cid == 3 or mode not in ('dgen', 'ddet')) else self.dl & 0xFF
        if mode in ('gen', 'init'):
            syn = g ^ (m if cid == 3 else 0)
        elif mode in ('det', 'ddet'):
            syn = g ^ m
        elif mode == 'dgen':
            syn = m
        else:
            syn = self.cl
        mask = 0x7F if cid == 0 else 0xFF
        sc = (syn & mask) | (0x80 if cid == 0 else 0)
        if mode in ('det', 'ddet'):
            s_ = syn & mask
            dec = decode(w, s_)
            err_n, mult_n = int(s_ == 0), int(dec[0] not in ('T', 'M'))
        else:
            err_n, mult_n = 1, 1
        x = (s['CB'] if cid == 2 else syn) & mask
        dec = decode(w, x)
        dol_in = self.dil
        if mode in ('det', 'ddet') and corr and dec[0] == 'data':
            b = dec[1] - (32 if cid == 3 else 0)
            if 0 <= b < 32:
                dol_in ^= 1 << b
        if s['LE_OUT']:
            self.dol = dol_in
        return dict(DATA_out=self.dol, DATA_oe=(~s['OE_BYTE_n']) & 0xF, SC=sc,
                    SC_oe=int(not s['OE_SC_n']), ERROR_n=err_n, MULT_n=mult_n,
                    DIL=self.dil, CL=self.cl, DL=self.dl)


def gen1(cycles, seed):
    rng = random.Random(seed)
    for _ in range(cycles):
        cid = rng.choice([0, 0, 0, 2, 3, 1])
        d = rng.getrandbits(32)
        if cid == 0:
            cb = encode(32, d) | (rng.randrange(2) << 7)
        else:
            cb = rng.getrandbits(8)
        nerr = rng.choice([0, 0, 1, 1, 1, 2, 3])
        for _ in range(nerr):
            k = rng.randrange(39)
            if k < 32:
                d ^= 1 << k
            else:
                cb ^= 1 << (k - 32)
        le_diag = int(rng.random() < 0.15)
        if le_diag and rng.random() < 0.7:     # a useful Diagnostic Latch word
            d = (d & ~0x1F00) | (rng.choice([0, 2, 3, 1]) << 8) | (rng.randrange(4) << 10) \
                | (rng.randrange(2) << 12)
        s = dict(DATA=d, CB=cb, LE_IN=int(rng.random() < 0.8), LE_OUT=int(rng.random() < 0.7),
                 LE_DIAG=le_diag, CODE_ID=cid, DIAG_MODE=rng.choice([0, 0, 0, 1, 2, 3]),
                 CORRECT=int(rng.random() < 0.7), OE_BYTE_n=rng.randrange(16),
                 OE_SC_n=int(rng.random() < 0.2))
        print(' '.join('%x' % s[f] for f in FIELDS))


def hexval(x):
    return -1 if any(c in x for c in 'xXzZ') else int(x, 16)


def check1(stim_path, trace_path, tag='am29c660'):
    stim = [dict(zip(FIELDS, [int(x, 16) for x in l.split()])) for l in open(stim_path) if l.strip()]
    trace = [[hexval(x) for x in l.split()] for l in open(trace_path) if l.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    chip = Slice(clocked=tag.endswith('_clk'))
    bad = corr = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = chip.step(s)
        got = dict(zip(TRACE, t))
        if s['LE_OUT'] and want['DATA_out'] != chip.dil:
            corr += 1
        diffs = [k for k in TRACE if want[k] != got[k]]
        if diffs:
            bad += 1
            if bad <= 10:
                print('%s line %d: ' % (tag, n) + ', '.join('%s want %x got %x' % (k, want[k], got[k]) for k in diffs))
    print('%s: %d cycles, %d mismatches (%d corrections)' % (tag, len(stim), bad, corr))
    return 1 if bad else 0


# ---------------------------------------------------------------- 64 bits
CFIELDS = 'DATA64 CBMEM LE_DIAG INTERNAL DIAG_MODE CORRECT LE_OUT'.split()


def cgen(cycles, seed):
    rng = random.Random(seed)
    loaded = False                # a Table 9 control word is in the latches
    for _ in range(cycles):
        d = rng.getrandbits(64)
        cb = encode(64, d)
        for _ in range(rng.choice([0, 0, 1, 1, 1, 2, 3])):
            k = rng.randrange(72)
            if k < 64:
                d ^= 1 << k
            else:
                cb ^= 1 << (k - 64)
        dm, corr = rng.choice([0, 0, 0, 1, 2, 3]), int(rng.random() < 0.7)
        le_diag = int(rng.random() < 0.15)
        if le_diag:                       # control fields for both slices (Table 9)
            d = (d & ~(0x1F << 8) & ~(0x1F << 40)) | ((0b10 | dm << 2 | corr << 4) << 8) \
                | ((0b11 | dm << 2 | corr << 4) << 40)
        loaded = loaded or bool(le_diag)
        s = dict(DATA64=d, CBMEM=cb, LE_DIAG=le_diag, INTERNAL=int(loaded and rng.random() < 0.15),
                 DIAG_MODE=dm, CORRECT=corr, LE_OUT=int(rng.random() < 0.75))
        print(' '.join('%x' % s[f] for f in CFIELDS))


def ccheck(stim_path, trace_path):
    """Word-level: the 64/72 code, not the slices."""
    stim = [dict(zip(CFIELDS, [int(x, 16) for x in l.split()])) for l in open(stim_path) if l.strip()]
    trace = [[hexval(x) for x in l.split()] for l in open(trace_path) if l.strip()]
    if len(stim) != len(trace):
        print('am29c660 64-bit: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    dl = dol = 0
    bad = corr_n = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        if s['LE_DIAG']:
            dl = s['DATA64']
        if s['INTERNAL']:
            dm, corr = (dl >> 10) & 3, (dl >> 12) & 1
        else:
            dm, corr = s['DIAG_MODE'], s['CORRECT']
        mode = mode_of(dm, corr, not s['LE_OUT'])
        dil = 0 if mode == 'init' else s['DATA64']
        if mode in ('gen', 'init'):
            sc = encode(64, dil)
        elif mode == 'dgen':
            sc = dl & 0xFF
        elif mode == 'pass':
            sc = s['CBMEM']
        else:
            sc = encode(64, dil) ^ (s['CBMEM'] if mode == 'det' else dl & 0xFF)
        err_n = mult_n = 1
        dol_in = dil
        if mode in ('det', 'ddet'):
            dec = decode(64, sc)
            err_n, mult_n = int(sc == 0), int(dec[0] not in ('T', 'M'))
            if corr and dec[0] == 'data':
                dol_in ^= 1 << dec[1]
                corr_n += 1
        if s['LE_OUT']:
            dol = dol_in
        want = [sc, err_n, mult_n, dol]
        if want != t:
            bad += 1
            if bad <= 10:
                print('am29c660 64-bit line %d (%s): want %s got %s' % (
                    n, mode, ' '.join('%x' % v for v in want), ' '.join('%x' % v for v in t)))
    print('am29c660 64-bit: %d cycles, %d mismatches (%d corrections)' % (len(stim), bad, corr_n))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen1(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check1(argv[2], argv[3], 'am29c660_clk' if argv[-1] == 'clk' else 'am29c660')
    if cmd == 'cgen':
        cgen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'ccheck':
        return ccheck(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
