#!/usr/bin/env python3
"""Reference model of the Am2964B/C dynamic memory controller.

Written from the datasheet's function tables
(docs/Am2964B-C_1985-databook.pdf: RAS output, CASO, address output and
refresh address counter tables), independently of the RTL. The tables are
kept as data below. The counter table's REFRESH COUNT column is read as the
refresh address on Q0-Q7: FF after a clear, minus one per refresh cycle, and
TC at 00 (or 00 and 80). That matches the text: the counter clears to zero
and the output multiplexer inverts it.

Usage:
    am2964_model.py selftest
    am2964_model.py gen CYCLES SEED > stim.txt
    am2964_model.py check stim.txt trace.txt

Stimulus lines (hex): A RSEL LE MSEL RFSH_n RASI_n CASI_n CLR_n TC128
  Applied in phases: LE LOW; A, RSEL, MSEL, CASI_n and TC128; LE; CLR_n;
  then RFSH_n and RASI_n together.
Trace lines (hex): Q RAS_n CASO_n TC_n REFADDR ROW COL RSEL
"""
import random
import sys

# RAS output function table: (RFSH, RASI, RSEL1, RSEL0) -> RAS0..RAS3 ('X' = any).
RAS_TABLE = [
    ('L', 'H', 'X', 'X', 'HHHH'),
    ('L', 'L', 'X', 'X', 'LLLL'),
    ('H', 'H', 'X', 'X', 'HHHH'),
    ('H', 'L', 'L', 'L', 'LHHH'),
    ('H', 'L', 'L', 'H', 'HLHH'),
    ('H', 'L', 'H', 'L', 'HHLH'),
    ('H', 'L', 'H', 'H', 'HHHL'),
]
# CASO function table: (RFSH, CASI) -> CASO.
CAS_TABLE = [('H', 'L', 'L'), ('H', 'H', 'H'), ('L', 'X', 'H')]
# Address output function table: (MSEL, RFSH) -> source.
ADDR_TABLE = [('H', 'H', 'ROW'), ('L', 'H', 'COL'), ('X', 'L', 'REFRESH')]
# Refresh address counter: after CLR the refresh address is FF; each refresh
# cycle ends with "Count - 1"; TC LOW at 00 (256 lines) or 00 and 80 (128).
CLEAR_ADDR = 0xFF
TC_AT = {256: (0x00,), 128: (0x00, 0x80)}


def lv(b):
    return 'H' if b else 'L'


def match(pat, vals):
    return all(p == 'X' or p == v for p, v in zip(pat, vals))


class DMC:
    def __init__(self):
        self.row = self.col = self.rsel = 0
        self.refaddr = CLEAR_ADDR            # the testbench starts the counter at 0
        self.rfsh_n = self.rasi_n = 1

    def step(self, a, rsel, le, msel, rfsh_n, rasi_n, casi_n, clr_n, tc128):
        if le:
            self.row, self.col, self.rsel = a & 0xFF, a >> 8, rsel
        if not clr_n:
            self.refaddr = CLEAR_ADDR
        # A refresh cycle (RFSH and RASI both LOW) ends at the first of them to rise.
        was = not self.rfsh_n and not self.rasi_n
        now = not rfsh_n and not rasi_n
        if was and not now and clr_n:
            self.refaddr = (self.refaddr - 1) & 0xFF
        self.rfsh_n, self.rasi_n = rfsh_n, rasi_n
        o = {}
        for pat in RAS_TABLE:
            if match(pat[:4], (lv(rfsh_n), lv(rasi_n), lv(self.rsel >> 1), lv(self.rsel & 1))):
                o['RAS_n'] = sum((c == 'H') << i for i, c in enumerate(pat[4]))
                break
        for pat in CAS_TABLE:
            if match(pat[:2], (lv(rfsh_n), lv(casi_n))):
                o['CASO_n'] = int(pat[2] == 'H')
                break
        for pat in ADDR_TABLE:
            if match(pat[:2], (lv(msel), lv(rfsh_n))):
                o['Q'] = {'ROW': self.row, 'COL': self.col, 'REFRESH': self.refaddr}[pat[2]]
                break
        o['TC_n'] = int(self.refaddr not in TC_AT[128 if tc128 else 256])
        o['REFADDR'], o['ROW'], o['COL'], o['RSEL'] = self.refaddr, self.row, self.col, self.rsel
        return o


KEYS = ('Q', 'RAS_n', 'CASO_n', 'TC_n', 'REFADDR', 'ROW', 'COL', 'RSEL')


def line(a, rsel, le, msel, rfsh_n, rasi_n, casi_n, clr_n, tc128):
    return '%x %x %x %x %x %x %x %x %x' % (a, rsel, le, msel, rfsh_n, rasi_n, casi_n, clr_n, tc128)


def selftest():
    errs = 0
    # Burst refresh after a clear (the datasheet's timing diagram): 256 RASI
    # pulses with RFSH held LOW walk FF, FE, ... 00; TC falls at 00, before
    # address zero is refreshed, and the 128-line TC also falls at 80.
    for tc128, lines in ((0, 256), (1, 128)):
        m = DMC()
        m.step(0, 0, 0, 0, 1, 1, 1, 0, tc128)                 # CLR
        m.step(0, 0, 0, 0, 0, 1, 1, 1, tc128)                 # RFSH LOW
        seen, tc_at = [], []
        for k in range(256):
            o = m.step(0, 0, 0, 0, 0, 0, 1, 1, tc128)         # RASI LOW: all RAS LOW
            if o['RAS_n'] != 0 or o['CASO_n'] != 1:
                errs += 1; print('selftest: refresh outputs wrong')
            seen.append(o['Q'])
            if not o['TC_n']:
                tc_at.append(k)
            m.step(0, 0, 0, 0, 0, 1, 1, 1, tc128)             # RASI HIGH: advance
        if seen != [(0xFF - k) & 0xFF for k in range(256)]:
            errs += 1; print('selftest: refresh sequence wrong')
        want = [255] if lines == 256 else [127, 255]
        if tc_at != want:
            errs += 1; print('selftest: %d-line TC at %s' % (lines, tc_at))
    # Memory cycle: row on MSEL HIGH, column on LOW, one RAS selected.
    m = DMC()
    o = m.step(0xBEEF, 2, 1, 1, 1, 0, 0, 1, 0)
    if (o['Q'], o['RAS_n'], o['CASO_n']) != (0xEF, 0b1011, 0):
        errs += 1; print('selftest: memory cycle %s' % o)
    o = m.step(0x1234, 0, 0, 0, 1, 0, 0, 1, 0)                # LE LOW: latched
    if (o['Q'], o['RAS_n']) != (0xBE, 0b1011):
        errs += 1; print('selftest: latch %s' % o)
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    rfsh_n = rasi_n = 1
    tc128 = 0
    n = 0
    while n < cycles:
        if rng.random() < 0.01:
            tc128 = rng.randrange(2)
        if rng.random() < 0.004:
            # A burst refresh, sometimes from a clear: RFSH held LOW, RASI
            # toggled past a terminal count.
            clr = rng.random() < 0.5
            print(line(rng.randrange(1 << 16), rng.randrange(4), 0, 1, 1, 1, 1, 0 if clr else 1, tc128))
            for _ in range(rng.randrange(100, 300)):
                print(line(rng.randrange(1 << 16), rng.randrange(4), 0, rng.randrange(2), 0, 0, rng.randrange(2), 1, tc128))
                print(line(rng.randrange(1 << 16), rng.randrange(4), 0, rng.randrange(2), 0, 1, rng.randrange(2), 1, tc128))
                n += 2
            rfsh_n, rasi_n = 0, 1
            continue
        n += 1
        r = rng.random()
        if r < 0.5:                                           # refresh-ish: toggle strobes
            if rng.random() < 0.7:
                rasi_n ^= 1
            if rng.random() < 0.2:
                rfsh_n ^= 1
        else:
            rfsh_n, rasi_n = rng.randrange(2), rng.randrange(2)
        print(line(rng.randrange(1 << 16), rng.randrange(4), int(rng.random() < 0.4),
                   rng.randrange(2), rfsh_n, rasi_n, rng.randrange(2),
                   int(rng.random() > 0.005), tc128))


def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1


def check(stim_path, trace_path):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    if len(stim) != len(trace):
        print('am2964: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    m = DMC()
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = m.step(*[int(x, 16) for x in s.split()])
        got = dict(zip(KEYS, [hexval(x) for x in tl.split()]))
        diff = [k for k in KEYS if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                k = diff[0]
                print('am2964 cycle %d: %s want %x got %s   stim: %s' % (
                    n, k, want[k], 'X' if got[k] < 0 else '%x' % got[k], s.strip()))
    print('am2964: %d cycles, %d mismatches' % (len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
