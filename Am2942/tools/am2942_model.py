#!/usr/bin/env python3
"""Reference model of the Am2942 timer/counter and DMA address generator.

Figure 4 (the Am2942 function table) is transcribed below as data. It runs
on the table-driven slice engine of ../../Am2940/tools/am2940_model.py, which
holds the Am2940's Figure 1 control modes, carries and DONE. The Am2942
shares those (the "Am2942 Control Modes" text matches the Am2940's word for
word). The RTL is not consulted.

Usage:
    am2942_model.py selftest
    am2942_model.py gen CYCLES SEED > stim.txt       (one chip)
    am2942_model.py check stim.txt trace.txt
    am2942_model.py cgen CYCLES SEED > stim.txt      (two chips, 16 bits)
    am2942_model.py ccheck stim.txt trace.txt

Stimulus lines (hex): I IE_n D_in OED_n ACI_n WCI_n      (D_in 8 or 16 bits)
Trace lines (hex), written by tb/tb_am2942.v:
    D_out D_oe ACO_n WCO_n DONE CR AC AR WC WCR
  D_out is the data multiplexer output (Y0-Y7), compared every cycle.
  Everything up to DONE is sampled before the rising edge of CP; the
  registers after it.
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2940', 'tools'))
import am2940_model as core  # noqa: E402

# Figure 4. Columns: Word Reg., Word Counter, Adr. Reg., Adr. Counter,
# Control Reg., Data Multiplexer Output.
# 'H' hold, 'D' load from DATA, 'COUNT' enable, 'ZERO' clear,
# 'WCR'/'AR' reinitialize from that register, 'HIGH' forced high.
H = 'H'
ALL = range(4)


def rows(r023, r1=None):
    return {m: (r1 if (m == 1 and r1) else r023) for m in ALL}


def rows_ct(r013, r2):
    return {m: (r2 if m == 2 else r013) for m in ALL}


FIG4 = {
    0x0: rows((H, H, H, H, 'D', 'HIGH')),                                   # WRCR
    0x1: rows((H, H, H, H, H, 'CR')),                                       # RDCR
    0x2: rows((H, H, H, H, H, 'WC')),                                       # RDWC
    0x3: rows((H, H, H, H, H, 'AC')),                                       # RDAC
    0x4: rows((H, 'WCR', H, 'AR', H, 'AC'), (H, 'ZERO', H, 'AR', H, 'AC')),  # REIN
    0x5: rows((H, H, 'D', 'D', H, 'WC')),                                   # LDAD
    0x6: rows(('D', 'D', H, H, H, 'HIGH'), ('D', 'ZERO', H, H, H, 'HIGH')),  # LDWC
    0x7: rows_ct((H, 'COUNT', H, 'COUNT', H, 'AC'), (H, H, H, 'COUNT', H, 'AC')),  # ENCT
    0x8: rows((H, 'COUNT', H, 'COUNT', 'D', 'CR')),                         # WCRT
    0x9: rows((H, 'COUNT', H, 'AR', H, 'AC')),                              # REAC
    0xA: rows((H, 'COUNT', H, 'COUNT', H, 'WC')),                           # RWCT
    0xB: rows((H, 'COUNT', H, 'COUNT', H, 'AC')),                           # RACT
    0xC: rows((H, 'WCR', H, 'AR', H, 'AC'), (H, 'ZERO', H, 'AR', H, 'AC')),  # RAWC
    0xD: rows((H, 'COUNT', 'D', 'D', H, 'WC')),                             # LDAT
    0xE: rows(('D', 'D', H, 'COUNT', H, 'HIGH'), ('D', 'ZERO', H, 'COUNT', H, 'HIGH')),  # LWCT
    0xF: rows((H, 'WCR', H, 'COUNT', H, 'WC'), (H, 'ZERO', H, 'COUNT', H, 'WC')),  # REWC
    0x10: rows_ct((H, 'COUNT', H, 'COUNT', H, 'AC'), (H, H, H, 'COUNT', H, 'AC')),  # IE HIGH, I3 LOW
    0x11: rows_ct((H, 'COUNT', H, 'COUNT', H, 'WC'), (H, H, H, 'COUNT', H, 'WC')),  # IE HIGH, I3 HIGH
}


def code(i, ie_n):
    return (0x10 | (i >> 3)) if ie_n else i


class Chip(core.Slice):
    def __init__(self):
        core.Slice.__init__(self, FIG4)


def cycle(chips, i, ie_n, d, oed_n, aci_n, wci_n):
    # The engine's address-output enable stands in for OED: the Am2942's
    # DATA lines are driven exactly when OED is LOW.
    t = core.array_cycle(chips, code(i, ie_n), d, oed_n, aci_n, wci_n)
    t['D_oe'] = t['A_oe']
    return t


KEYS = ('D_out', 'D_oe', 'ACO_n', 'WCO_n', 'DONE', 'CR', 'AC', 'AR', 'WC', 'WCR')


def selftest():
    errs = 0
    # Note 2: instructions 0-7 do to the registers what the Am2940's do.
    for i in range(8):
        for m in ALL:
            if FIG4[i][m][:5] != core.TABLE1[i][m][:5]:
                errs += 1; print('selftest: instruction %d mode %d differs from the Am2940' % (i, m))
    # Disabled instructions act as ENABLE COUNTERS.
    for k in (0x10, 0x11):
        for m in ALL:
            if FIG4[k][m][:5] != FIG4[7][m][:5]:
                errs += 1; print('selftest: disable %x mode %d is not ENCT' % (k, m))
    # The T/C group: 8-F each enable whichever counter they do not load.
    for i in range(8, 16):
        for m in (0, 1, 3):
            _, wc, _, ac, _, _ = FIG4[i][m]
            if 'COUNT' not in (wc, ac):
                if i != 0xC:
                    errs += 1; print('selftest: T/C instruction %x counts nothing' % i)

    rng = random.Random(2)
    # DMA transfers on two chips, counting with IE HIGH (I3 LOW).
    for mode in ALL:
        for down in (0, 1):
            for _ in range(30):
                n = rng.randrange(1, 600)
                start = rng.randrange(1 << 16)
                ch = [Chip(), Chip()]
                cr = (down << 2) | mode
                cycle(ch, 0x0, 0, cr | (cr << 8), 1, 0, 0)
                cycle(ch, 0x5, 0, start, 1, 0, 0)
                step = -1 if down else 1
                last = (start + step * (n - 1)) & 0xFFFF
                cycle(ch, 0x6, 0, {0: n, 1: n, 2: last, 3: (-n) & 0xFFFF}[mode], 1, 0, 0)
                addrs = []
                for _ in range(n + 5):
                    t = cycle(ch, 0x0, 1, 0, 0, 0, 0)                      # IE HIGH
                    addrs.append(t['D_out'])
                    if (t['WCO_n'] == 0) if mode == 3 else t['DONE']:
                        break
                if addrs != [(start + step * k) & 0xFFFF for k in range(n)]:
                    errs += 1; print('selftest: DMA mode %d down %d n %d failed' % (mode, down, n))
    # Timer (mode 3): load the two's complement of N with LWCT, count with
    # RWCT; WCO falls on the Nth count, and REWC restarts the period.
    for _ in range(50):
        n = rng.randrange(1, 256)
        ch = [Chip()]
        cycle(ch, 0x8, 0, 3, 1, 1, 1)
        cycle(ch, 0xE, 0, (-n) & 0xFF, 1, 1, 1)
        for period in range(2):
            got = None
            for k in range(1, 300):
                t = cycle(ch, 0xA, 0, 0, 1, 1, 0)
                if t['WCO_n'] == 0:
                    got = k; break
            if got != n:
                errs += 1; print('selftest: timer n %d period %d fired at %s' % (n, period, got))
            cycle(ch, 0xF, 0, 0, 1, 1, 1)
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, nch):
    rng = random.Random(seed)
    top = (1 << (8 * nch)) - 1
    for _ in range(cycles):
        i = rng.randrange(16)
        d = rng.randrange(top + 1)
        if i & 7 == 0 and nch > 1 and rng.random() < 0.9:
            d = (d & ~0x700) | ((d & 7) << 8)                    # same mode in both chips
        if i & 7 in (5, 6) and rng.random() < 0.3:
            d = rng.choice([0, 1, 2, top, top - 1, 0x100, 0xFF])
        print('%x %x %x %x %x %x' % (i, int(rng.random() < 0.25), d, int(rng.random() < 0.3),
                                     int(rng.random() < 0.2), int(rng.random() < 0.2)))


def check(stim_path, trace_path, nch):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am2942' if nch == 1 else 'am2942 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    ch = [Chip() for _ in range(nch)]
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = cycle(ch, *[int(x, 16) for x in s.split()])
        got = dict(zip(KEYS, [core.hexval(x) for x in tl.split()]))
        diff = [k for k in KEYS if want[k] != got[k]]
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
