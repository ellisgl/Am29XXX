#!/usr/bin/env python3
"""Reference model of the Am29338 32-bit byte queue.

Written from the datasheet (docs/Am29338_1988-databook.pdf, pp. 3-115..3-138)
separately from the RTL. The queue is modelled as a 128-byte circular
buffer: byte k queued since RESET lives in memory slice k mod 4, row
(k / 4) mod 32, i.e. at linear address k mod 128.

  - Queue (QCLK, QEN): n bytes (Table 1). Byte i (i < n) is input byte
    i XOR BSW (Table 3 is out[j] = in[j ^ BSW]) with its PD bit. They are
    written while QCLK is LOW; the queue pointer and the queue count
    register advance by n on the rising edge.
  - Dequeue (DQCLK, DQEN): m bytes (Table 2, 0000 = 16); pointers and the
    dequeue count register advance by m on the rising edge.
  - Y byte i = the byte at dequeue pointer + 4*POS + i (each slice's
    dequeue pointer is set to POS rows on RESET or RXMIT, Figure 2).
  - Flags from the per-slice detectors: slice s is empty when its queue and
    dequeue pointers (6 bits, rows mod 64) are equal, full when they differ
    by 32. FULL = all slices full, A-FULL = any, EMPTY = all slices empty,
    A-EMPTY = any. (selftest: with POS = 0 these are count = 128, > 124,
    = 0, < 4.)
  - CNT = queue count - dequeue count, 7 bits.
  - PDERR: an even-parity error in any byte to be queued. PYERR: in any of
    the four Y bytes.
  - RESET (LOW): both pointers and counts to zero (dequeue pointer to POS).
    RXMIT (LOW): dequeue pointer and count only.

One stimulus line is one cycle: inputs applied with both clocks HIGH and
RESET/RXMIT applied as levels; then, for each clock whose pulse bit is set,
a LOW phase (the "mid" sample is taken here) and a rising edge; then the
final sample.

Usage:
    am29338_model.py selftest
    am29338_model.py gen <cycles> <seed> [clk]
    am29338_model.py check <stim> <trace> [clk]
    am29338_model.py cgen <cycles> <seed>
    am29338_model.py ccheck <stim> <trace>
Stimulus (hex): D PD BQ BSW QEN_n BDQ DQEN_n OE_n RESET_n RXMIT_n POS QP DQP
Trace (hex):    mid: Y PY PYERR | Y Y_oe PY PYERR PDERR FULL AFULL EMPTY
                AEMPTY CNT | M0 .. M127 (the RAM, 9 bits, parity on top)
With 'clk' (Am29338_CLK: one CLK edge per line, QP = DQP = 1) the mid
sample is not checked.
"""
import random
import sys

FIELDS = 'D PD BQ BSW QEN_n BDQ DQEN_n OE_n RESET_n RXMIT_n POS QP DQP'.split()
FINAL = 'Y Y_oe PY PYERR PDERR FULL AFULL EMPTY AEMPTY CNT'.split()


def par8(b):
    return bin(b & 0xFF).count('1') & 1


def nq(bq):                       # Table 1
    return {1: 1, 2: 2, 3: 3, 0: 4}[bq]


def ndq(bdq):                     # Table 2
    return bdq or 16


class Am29338:
    def __init__(self):
        self.mem = [0] * 128       # 9 bits: parity << 8 | byte
        self.qtot = 0              # bytes queued since RESET, mod 256
        self.dtot = 0              # bytes dequeued since RESET/RXMIT, mod 256
        self.dpos = 0              # POS captured at the last RESET/RXMIT
        self.qc = 0                # queue count register, 7 bits
        self.dc = 0                # dequeue count register, 7 bits

    def ybytes(self):
        base = self.dtot + 4 * self.dpos
        return [self.mem[(base + i) % 128] for i in range(4)]

    def flags(self):
        full, empty = [], []
        for s in range(4):
            qp = ((self.qtot + 3 - s) // 4) % 64
            dp = ((self.dtot + 3 - s) // 4 + self.dpos) % 64
            empty.append(qp == dp)
            full.append((qp - dp) % 64 == 32)
        return dict(FULL=int(all(full)), AFULL=int(any(full)),
                    EMPTY=int(all(empty)), AEMPTY=int(any(empty)))

    def outputs(self, s):
        yb = self.ybytes()
        y = sum((b & 0xFF) << (8 * i) for i, b in enumerate(yb))
        py = sum((b >> 8) << i for i, b in enumerate(yb))
        pyerr = int(any(par8(b) != (b >> 8) for b in yb))
        n = nq(s['BQ'])
        pderr = 0
        for i in range(n):
            j = i ^ s['BSW']
            if par8(s['D'] >> (8 * j)) != (s['PD'] >> j) & 1:
                pderr = 1
        o = dict(Y=y, Y_oe=int(not s['OE_n']), PY=py, PYERR=pyerr, PDERR=pderr,
                 CNT=(self.qc - self.dc) % 128)
        o.update(self.flags())
        return o

    def step(self, s):
        if not s['RESET_n']:
            self.qtot = self.dtot = self.qc = self.dc = 0
            self.dpos = s['POS']
        elif not s['RXMIT_n']:
            self.dtot = self.dc = 0
            self.dpos = s['POS']
        qgo = s['QP'] and not s['QEN_n'] and s['RESET_n']
        dgo = s['DQP'] and not s['DQEN_n'] and s['RESET_n'] and s['RXMIT_n']
        n = nq(s['BQ'])
        if qgo:                                   # QCLK LOW: write
            for i in range(n):
                j = i ^ s['BSW']
                b = ((s['D'] >> (8 * j)) & 0xFF) | (((s['PD'] >> j) & 1) << 8)
                self.mem[(self.qtot + i) % 128] = b
        mid = self.outputs(s)
        if qgo:                                   # rising edges
            self.qtot = (self.qtot + n) % 256
            self.qc = (self.qc + n) % 128
        if dgo:
            m = ndq(s['BDQ'])
            self.dtot = (self.dtot + m) % 256
            self.dc = (self.dc + m) % 128
        return mid, self.outputs(s), list(self.mem)

    def count(self):
        return (self.qtot - self.dtot) % 256


def selftest():
    bad = 0
    c = Am29338()
    for q in range(256):
        for cnt in range(129):
            c.qtot, c.dtot, c.dpos = q, (q - cnt) % 256, 0
            f = c.flags()
            want = dict(FULL=int(cnt == 128), AFULL=int(cnt > 124),
                        EMPTY=int(cnt == 0), AEMPTY=int(cnt < 4))
            if f != want:
                bad += 1
                if bad < 5:
                    print('flags q=%d count=%d: %s want %s' % (q, cnt, f, want))
    # Figures 6 and 7: queue BA, then EDC; dequeue A, then CB.
    c = Am29338()
    base = dict(D=0, PD=0, BQ=0, BSW=0, QEN_n=1, BDQ=1, DQEN_n=1, OE_n=0,
                RESET_n=1, RXMIT_n=1, POS=0, QP=1, DQP=1)
    def run(**kw):
        s = dict(base); s.update(kw)
        for b in range(4):
            s['PD'] = s.get('PD', 0) | (par8(s['D'] >> 8 * b) << b)
        return c.step(s)[1]
    run(D=0x4241, BQ=2, QEN_n=0)
    run(D=0x454443, BQ=3, QEN_n=0)
    o = run()
    if o['Y'] != 0x44434241 or o['CNT'] != 5:
        bad += 1; print('Figure 6: Y %08x CNT %d' % (o['Y'], o['CNT']))
    o = run(BDQ=1, DQEN_n=0)
    if o['Y'] != 0x45444342:
        bad += 1; print('Figure 7b: Y %08x' % o['Y'])
    o = run(BDQ=2, DQEN_n=0)
    if o['Y'] & 0xFFFF != 0x4544 or o['CNT'] != 2:
        bad += 1; print('Figure 7c: Y %08x' % o['Y'])
    # Table 3: BSW reorders ABCD.
    for bsw, want in ((0, 0x41424344), (1, 0x42414443), (2, 0x43444142), (3, 0x44434241)):
        c = Am29338()
        o = run(D=0x41424344, BQ=0, BSW=bsw, QEN_n=0)
        if o['Y'] != want:
            bad += 1; print('Table 3 BSW=%d: %08x want %08x' % (bsw, o['Y'], want))
    # Figure 5: 16 bytes queued, 8 dequeued, RXMIT: COUNT 16, Y = 3210.
    c = Am29338()
    for k in range(4):
        run(D=sum((4 * k + i) << 8 * i for i in range(4)), BQ=0, QEN_n=0)
    run(BDQ=8, DQEN_n=0)
    o = run()
    if o['CNT'] != 8 or o['Y'] != 0x0B0A0908:
        bad += 1; print('Figure 5a: CNT %d Y %08x' % (o['CNT'], o['Y']))
    o = run(RXMIT_n=0)
    if o['CNT'] != 16 or o['Y'] != 0x03020100:
        bad += 1; print('Figure 5b: CNT %d Y %08x' % (o['CNT'], o['Y']))
    # Figure 4: POS k shows bytes 4k..4k+3.
    for pos in range(4):
        c = Am29338()
        run(RESET_n=0, POS=pos)
        for k in range(4):
            run(D=sum((4 * k + i) << 8 * i for i in range(4)), BQ=0, QEN_n=0)
        o = run()
        want = sum((4 * pos + i) << 8 * i for i in range(4))
        if o['Y'] != want:
            bad += 1; print('Figure 4 POS %d: %08x' % (pos, o['Y']))
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def rand_line(rng, chip, qtotal, clk, wide, pos):
    """One stimulus line that never over- or underflows chip (POS 0 view)."""
    s = dict(D=rng.getrandbits(32), PD=0, BQ=rng.randrange(4), BSW=rng.randrange(4),
             QEN_n=1, BDQ=rng.randrange(16) if wide else rng.randrange(4) + 1,
             DQEN_n=1, OE_n=int(rng.random() < 0.1), RESET_n=1, RXMIT_n=1, POS=pos,
             QP=1, DQP=1)
    s['BDQ'] &= 0xF
    for b in range(4):
        p = par8(s['D'] >> 8 * b) ^ int(rng.random() < 0.03)
        s['PD'] |= p << b
    r = rng.random()
    if r < 0.01:                       # the enables must have no effect
        s['RESET_n'] = 0
        s['QEN_n'], s['DQEN_n'] = rng.randrange(2), rng.randrange(2)
        return s, 0
    if r < 0.02 and qtotal <= 128:
        s['RXMIT_n'] = 0
        s['DQEN_n'] = rng.randrange(2)
        return s, qtotal
    cnt = chip.count()
    if rng.random() < 0.7:
        s['BDQ'] = rng.randrange(4) + 1
    fill = (rand_line.n // 300) % 2 == 0       # alternate filling and draining
    rand_line.n += 1
    if 128 - cnt >= nq(s['BQ']) and rng.random() < (0.9 if fill else 0.3):
        s['QEN_n'] = 0
    if cnt >= ndq(s['BDQ']) and rng.random() < (0.15 if fill else 0.8):
        s['DQEN_n'] = 0
    if not clk:
        s['QP'] = int(rng.random() < 0.8)
        s['DQP'] = int(rng.random() < 0.8)
    if not s['QEN_n'] and s['QP']:
        qtotal += nq(s['BQ'])
    return s, qtotal


rand_line.n = 0


def gen(cycles, seed, clk):
    rng = random.Random(seed)
    chip = Am29338()
    qtotal, pos = 0, 0
    first = dict(D=0, PD=0, BQ=0, BSW=0, QEN_n=1, BDQ=1, DQEN_n=1, OE_n=0,
                 RESET_n=0, RXMIT_n=1, POS=0, QP=1, DQP=1)
    print(' '.join('%x' % first[f] for f in FIELDS))
    chip.step(first)
    prev_held, prev_pos = True, 0
    for _ in range(cycles - 1):
        s, qtotal = rand_line(rng, chip, qtotal, clk, True, pos)
        if not s['RESET_n'] and rng.random() < 0.5:
            # POS is a strap: change it only while RESET and RXMIT are HIGH,
            # so that the next RESET/RXMIT takes the new value.
            pos = rng.randrange(4) if rng.random() < 0.5 else 0
        held = not s['RESET_n'] or not s['RXMIT_n']
        if held and prev_held:
            s['POS'] = prev_pos
        prev_held, prev_pos = held, s['POS']
        print(' '.join('%x' % s[f] for f in FIELDS))
        chip.step(s)


def parse_trace(line):
    mid, fin, mem = line.split('|')
    v = lambda t: [int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in t.split()]
    m, f = v(mid), v(fin)
    return dict(zip(('Y', 'PY', 'PYERR'), m)), dict(zip(FINAL, f)), v(mem)


def check(stim_path, trace_path, clk, tag='am29338'):
    stim = [dict(zip(FIELDS, [int(x, 16) for x in l.split()])) for l in open(stim_path) if l.strip()]
    trace = [l for l in open(trace_path) if l.strip()]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    chip = Am29338()
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        wmid, wfin, wmem = chip.step(s)
        gmid, gfin, gmem = parse_trace(tl)
        diffs = [('', k, wfin[k], gfin[k]) for k in FINAL if wfin[k] != gfin[k]]
        if not clk:
            diffs += [('mid ', k, wmid[k], gmid[k]) for k in ('Y', 'PY', 'PYERR') if wmid[k] != gmid[k]]
        if wmem != gmem:
            a = next(i for i in range(128) if wmem[i] != gmem[i])
            diffs.append(('', 'M%d' % a, wmem[a], gmem[a]))
        if diffs:
            bad += 1
            if bad <= 10:
                print('%s line %d: ' % (tag, n) + ', '.join('%s%s want %x got %x' % d for d in diffs[:4]))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


# Horizontal cascade: four chips, POS 0..3, one common clock (Figures 3, 4).
CFIELDS = 'D PD BQ BSW QEN_n BDQ DQEN_n OE_n RESET_n RXMIT_n'.split()


def cgen(cycles, seed):
    rng = random.Random(seed)
    chip = Am29338()
    qtotal = 0
    first = dict(D=0, PD=0, BQ=0, BSW=0, QEN_n=1, BDQ=1, DQEN_n=1, OE_n=0,
                 RESET_n=0, RXMIT_n=1, POS=0, QP=1, DQP=1)
    print(' '.join('%x' % first[f] for f in CFIELDS))
    chip.step(first)
    for _ in range(cycles - 1):
        s, qtotal = rand_line(rng, chip, qtotal, True, True, 0)
        print(' '.join('%x' % s[f] for f in CFIELDS))
        chip.step(s)


def ccheck(stim_path, trace_path):
    """Trace line: Y128 FULL AFULL EMPTY AEMPTY CNT (chip 0's flags)."""
    stim = [dict(zip(CFIELDS, [int(x, 16) for x in l.split()])) for l in open(stim_path) if l.strip()]
    trace = [l.split() for l in open(trace_path) if l.strip()]
    if len(stim) != len(trace):
        print('am29338 cascade: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chips = [Am29338() for _ in range(4)]
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        outs = []
        for k, c in enumerate(chips):
            s2 = dict(s, POS=k, QP=1, DQP=1)
            outs.append(c.step(s2)[1])
        y = sum(o['Y'] << (32 * k) for k, o in enumerate(outs))
        want = [y] + [outs[0][f] for f in ('FULL', 'AFULL', 'EMPTY', 'AEMPTY', 'CNT')]
        got = [int(x, 16) if 'x' not in x else -1 for x in t]
        if want != got:
            bad += 1
            if bad <= 10:
                print('am29338 cascade line %d: want %s got %s' % (n, ' '.join('%x' % w for w in want), ' '.join(t)))
    print('am29338 cascade: %d cycles, %d mismatches' % (len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    clk = argv[-1] == 'clk'
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]), clk)
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], clk, 'am29338_clk' if clk else 'am29338')
    if cmd == 'cgen':
        cgen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'ccheck':
        return ccheck(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
