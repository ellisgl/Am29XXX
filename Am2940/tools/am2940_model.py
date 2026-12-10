#!/usr/bin/env python3
"""Reference model of the Am2940 DMA address generator slice.

Written from the Am2940 datasheet (docs/Am2940_1985-databook.pdf, AMD 1985
databook pp. 5-268..5-278) independently of the RTL: Table I (instructions by
control mode) and Figure 1 (control modes, DONE) are kept as data below. The
selftest checks the tables for consistency and runs complete 16-bit DMA
transfers on a two-slice array in every control mode.

Usage:
    am2940_model.py selftest
    am2940_model.py gen CYCLES SEED > stim.txt       (one slice)
    am2940_model.py check stim.txt trace.txt
    am2940_model.py cgen CYCLES SEED > stim.txt      (two slices, 16 bits)
    am2940_model.py ccheck stim.txt trace.txt

Stimulus lines (hex): I D_in OEA_n ACI_n WCI_n      (D_in 8 or 16 bits)
Trace lines (hex), written by tb/tb_am2940.v:
    D_out D_oe A A_oe ACO_n WCO_n DONE CR AC AR WC WCR
  Everything up to DONE is sampled before the rising edge of CP; the
  registers after it. D_out is compared only while D_oe is HIGH. For the
  cascade, carries come from the top slice, DONE is the wired-AND, CR is the
  slices' control registers side by side (3 bits each, top slice first).
"""
import random
import sys

M = 0xFF

# Table I. For each instruction, by control mode (0-3): the next value of
# WCR, WC, AR, AC, CR, and what the DATA lines do.
# 'H' = hold. 'COUNT' = enabled to count. 'Z' = high impedance.
_T = {
    'WRCR': ('H', 'H', 'H', 'H', 'D', 'INPUT'),
    'RDCR': ('H', 'H', 'H', 'H', 'H', 'CR'),
    'RDWC': ('H', 'H', 'H', 'H', 'H', 'WC'),
    'RDAC': ('H', 'H', 'H', 'H', 'H', 'AC'),
    'REIN023': ('H', 'WCR', 'H', 'AR', 'H', 'Z'),
    'REIN1':   ('H', 'ZERO', 'H', 'AR', 'H', 'Z'),
    'LOAD': ('H', 'H', 'D', 'D', 'H', 'INPUT'),
    'LDWC023': ('D', 'D', 'H', 'H', 'H', 'INPUT'),
    'LDWC1':   ('D', 'ZERO', 'H', 'H', 'H', 'INPUT'),
    'ENCT013': ('H', 'COUNT', 'H', 'COUNT', 'H', 'Z'),
    'ENCT2':   ('H', 'H', 'H', 'COUNT', 'H', 'Z'),
}
TABLE1 = {
    0: {m: _T['WRCR'] for m in range(4)},
    1: {m: _T['RDCR'] for m in range(4)},
    2: {m: _T['RDWC'] for m in range(4)},
    3: {m: _T['RDAC'] for m in range(4)},
    4: {0: _T['REIN023'], 1: _T['REIN1'], 2: _T['REIN023'], 3: _T['REIN023']},
    5: {m: _T['LOAD'] for m in range(4)},
    6: {0: _T['LDWC023'], 1: _T['LDWC1'], 2: _T['LDWC023'], 3: _T['LDWC023']},
    7: {0: _T['ENCT013'], 1: _T['ENCT013'], 2: _T['ENCT2'], 3: _T['ENCT013']},
}

# Figure 1: control mode -> (word counter direction, DONE if WCI LOW,
# DONE if WCI HIGH).
FIG1 = {
    0: ('DEC',  'WC == 1',        'WC == 0'),
    1: ('INC',  'WC + 1 == WCR',  'WC == WCR'),
    2: ('HOLD', 'WC == AC',       'WC == AC'),
    3: ('INC',  'LOW',            'LOW'),
}


class Slice:
    def __init__(self, table=None):
        self.table = table or TABLE1
        self.cr = self.ac = self.ar = self.wc = self.wcr = 0

    def outputs(self, i, oea_n, aci_n, wci_n):
        mode, down = self.cr & 3, self.cr >> 2
        data = self.table[i][mode][5]
        o = {}
        o['D_oe'] = int(data in ('CR', 'WC', 'AC'))
        o['D_out'] = {'CR': 0xF8 | self.cr, 'WC': self.wc, 'AC': self.ac, 'HIGH': M}.get(data, 0)
        o['A'], o['A_oe'] = self.ac, 1 - oea_n
        # Carry out: active LOW, counter at its terminal count and carry in.
        aterm = self.ac == (0 if down else M)
        wdir = FIG1[mode][0]
        wterm = {'DEC': self.wc == 0, 'INC': self.wc == M, 'HOLD': False}[wdir]
        o['ACO_n'] = int(not (not aci_n and aterm))
        o['WCO_n'] = int(not (not wci_n and wterm))
        cond = FIG1[mode][2 if wci_n else 1]
        if cond == 'LOW':
            o['DONE'] = 0
        else:
            o['DONE'] = int(eval(cond, {}, {'WC': self.wc, 'WCR': self.wcr, 'AC': self.ac})
                            if '+' not in cond else ((self.wc + 1) & M) == self.wcr)
        return o

    def clock(self, i, d, aci_n, wci_n):
        mode, down = self.cr & 3, self.cr >> 2
        wcr, wc, ar, ac, cr, _ = self.table[i][mode]
        old = dict(WCR=self.wcr, WC=self.wc, AR=self.ar, AC=self.ac, CR=self.cr)

        def nxt(spec, name, count):
            if spec == 'H':
                return old[name]
            if spec == 'D':
                return d & (7 if name == 'CR' else M)
            if spec == 'ZERO':
                return 0
            if spec == 'COUNT':
                return count()
            return old[spec]                    # 'WCR' or 'AR'
        wdir = FIG1[mode][0]
        self.wcr = nxt(wcr, 'WCR', None)
        self.wc = nxt(wc, 'WC', lambda: old['WC'] if wci_n or wdir == 'HOLD' else
                      (old['WC'] + (1 if wdir == 'INC' else -1)) & M)
        self.ar = nxt(ar, 'AR', None)
        self.ac = nxt(ac, 'AC', lambda: old['AC'] if aci_n else
                      (old['AC'] + (-1 if down else 1)) & M)
        self.cr = nxt(cr, 'CR', None)


def array_cycle(sl, i, d, oea_n, aci_n, wci_n):
    """N slices, LSB first: carries ripple, DONE is wired-AND."""
    outs = []
    a_in, w_in = aci_n, wci_n
    for k, s in enumerate(sl):
        o = s.outputs(i, oea_n, a_in, w_in)
        o['_aci'], o['_wci'] = a_in, w_in
        outs.append(o)
        a_in, w_in = o['ACO_n'], o['WCO_n']
    t = {}
    t['D_out'] = sum(o['D_out'] << (8 * k) for k, o in enumerate(outs))
    t['D_oe'] = outs[0]['D_oe']
    t['A'] = sum(o['A'] << (8 * k) for k, o in enumerate(outs))
    t['A_oe'] = outs[0]['A_oe']
    t['ACO_n'], t['WCO_n'] = outs[-1]['ACO_n'], outs[-1]['WCO_n']
    t['DONE'] = int(all(o['DONE'] for o in outs))
    for k, s in enumerate(sl):
        s.clock(i, (d >> (8 * k)) & M, outs[k]['_aci'], outs[k]['_wci'])
    t['CR'] = 0
    for s in reversed(sl):
        t['CR'] = (t['CR'] << 3) | s.cr
    for name in ('AC', 'AR', 'WC', 'WCR'):
        t[name] = sum(getattr(s, name.lower()) << (8 * k) for k, s in enumerate(sl))
    return t


KEYS = ('D_out', 'D_oe', 'A', 'A_oe', 'ACO_n', 'WCO_n', 'DONE', 'CR', 'AC', 'AR', 'WC', 'WCR')


def selftest():
    errs = 0
    # Table I: reads change nothing; only WRCR touches CR; data lines are
    # driven only by the reads.
    for i, by_mode in TABLE1.items():
        for mode, row in by_mode.items():
            if row[5] in ('CR', 'WC', 'AC') and row[:5] != ('H',) * 5:
                errs += 1; print('selftest: read %d changes state' % i)
            if (row[4] != 'H') != (i == 0):
                errs += 1; print('selftest: CR written by %d' % i)
    # Full 16-bit transfers on two slices: count the ENABLE COUNTERS cycles
    # until DONE (or WCO for mode 3) and check the address sequence.
    rng = random.Random(1)
    for mode in range(4):
        for down in (0, 1):
            for _ in range(40):
                n = rng.randrange(1, 600)
                start = rng.randrange(1 << 16)
                sl = [Slice(), Slice()]
                cr = (down << 2) | mode
                array_cycle(sl, 0, cr | (cr << 8), 0, 0, 0)            # WRCR
                array_cycle(sl, 5, start, 0, 0, 0)                     # LOAD ADDRESS
                step = -1 if down else 1
                last = (start + step * (n - 1)) & 0xFFFF
                wcount = {0: n, 1: n, 2: last, 3: (-n) & 0xFFFF}[mode]
                array_cycle(sl, 6, wcount, 0, 0, 0)                    # LOAD WORD COUNT
                addrs = []
                for _ in range(n + 5):
                    t = array_cycle(sl, 7, 0, 0, 0, 0)                 # ENABLE COUNTERS
                    addrs.append(t['A'])
                    flag = (t['WCO_n'] == 0) if mode == 3 else t['DONE']
                    if flag:
                        break
                want = [(start + step * k) & 0xFFFF for k in range(n)]
                if addrs != want:
                    errs += 1
                    print('selftest: mode %d down %d n %d: %d transfers, want %d' % (
                        mode, down, n, len(addrs), n))
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, nsl):
    rng = random.Random(seed)
    top = (1 << (8 * nsl)) - 1
    for _ in range(cycles):
        i = rng.choice([0, 1, 2, 3, 4, 5, 6] + [7] * 9)
        d = rng.randrange(top + 1)
        if i == 0 and nsl > 1 and rng.random() < 0.9:
            d = (d & ~0x700) | ((d & 7) << 8)                    # same mode in both slices
        if i in (5, 6) and rng.random() < 0.3:
            d = rng.choice([0, 1, 2, top, top - 1, 0x100, 0xFF])  # near the terminal counts
        print('%x %x %x %x %x' % (i, d, int(rng.random() < 0.2),
                                  int(rng.random() < 0.2), int(rng.random() < 0.2)))


def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1


def check(stim_path, trace_path, nsl):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am2940' if nsl == 1 else 'am2940 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    sl = [Slice() for _ in range(nsl)]
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = array_cycle(sl, *[int(x, 16) for x in s.split()])
        got = dict(zip(KEYS, [hexval(x) for x in tl.split()]))
        keys = [k for k in KEYS if not (k == 'D_out' and not want['D_oe'])]
        diff = [k for k in keys if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                g = got[diff[0]]
                print('%s cycle %d: %s want %x got %s   stim: %s' % (
                    tag, n, diff[0], want[diff[0]], 'X' if g < 0 else '%x' % g, s.strip()))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd in ('gen', 'cgen'):
        gen(int(argv[2]), int(argv[3]), 1 if cmd == 'gen' else 2)
        return 0
    if cmd in ('check', 'ccheck'):
        return check(argv[2], argv[3], 1 if cmd == 'check' else 2)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
