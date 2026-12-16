#!/usr/bin/env python3
"""Reference model of the Am29540 programmable FFT address sequencer.

Written from the 1985 data book (pin and detailed descriptions, Figures 1-4
and the sixteen 16-point flow graphs), separately from the RTL. The data
book gives the address sequences only as flow graphs; the rules here were
read from them and are checked, in the selftest, by running real FFTs (every
radix, DIT/DIF, input order and in-place/non-in-place mode) through the
addresses the chip produces. Readings are in docs/datasheet-notes.md.

The chip is a butterfly counter (column P, butterfly B) and two offset
registers; all sixteen "counters" are functions of them:
  R = 2 or 4, N points (Figure 1), S = log_R N columns, N/R butterflies each.
  span s = N/R^(P+1) with PSD_n HIGH (normal input), R^P with PSD_n LOW.
  AS 0-3  in-place data   (B/s)*R*s + B%s + q*s
  AS 4-7  alternate data  B + q*N/R          (non-in-place: the other bank)
  AS 8-10 coefficient     exponent c of W_N, times 1, 2, 3, left-justified
  AS 11   shading         8000h minus the AS 8 address (N/2 - c, the mirror point)
  AS 12-15 RVI data       radix-2 real-valued-input, 2N points
All data addresses are OR'ed with the offset above the transform length.

Usage:
    am29540_model.py selftest
    am29540_model.py gen <cycles> <seed>
    am29540_model.py check <stim> <trace>
"""
import cmath
import random
import sys

FIELDS = 'TL TSEL_n TSTRB_n RADIX4 PSD_n DIT SEL_n STRB_n I AS OE_n A_in'.split()
OUTS = 'A_out A_oe ODD ITCOMP FFTCOMP'.split()
STATE = 'TLQ TYQ P B OFFC OFFR'.split()
TRACE = OUTS + STATE
GATED = {'A_out': 'A_oe'}
HOLD, RESET, LOAD, COUNT = range(4)


def rev(x, w, r):
    """Reverse the low w digits of r bits of x."""
    y = 0
    for _ in range(max(w, 0)):
        y = y << r | (x & ((1 << r) - 1))
        x >>= r
    return y


def geometry(tl, radix4):
    """(R, r, L, S): radix, bits per digit, log2 N, columns."""
    if radix4:
        lg = 2 * (tl // 2 + 1)
        return 4, 2, lg, lg // 2
    return 2, 1, tl + 1, tl + 1


def addresses(tl, ty, p, b):
    """All sixteen AS values (without offsets) plus the flags, for a state."""
    radix4, psd, dit = ty >> 2 & 1, ty >> 1 & 1, ty & 1
    R, r, lg, S = geometry(tl, radix4)
    n = 1 << lg
    nb = n // R
    p = min(p, S - 1)
    b &= nb - 1
    s = n // R ** (p + 1) if psd else R ** p
    g, j = b // s, b % s
    if not dit:
        c = j * R ** p if psd else rev(g, S - 1 - p, r) * R ** p
    else:
        c = rev(g, p, r) * s if psd else j * n // R ** (p + 1)
    sh = 16 - lg
    a = [(g * R * s + j + q * s) & (n - 1) for q in range(4)]
    a += [(b + q * n // R) & (n - 1) for q in range(4)]
    a += [(m * c << sh) & 0xFFFF for m in (1, 2, 3)]
    a += [(0x8000 - (c << sh)) & 0xFFFF]
    # RVI: 2N points, radix-2 columns of N/4 four-address butterflies
    rl = tl + 2
    rv = ((b >> p) << (p + 2)) | ((b & ((1 << p) - 1)) << 1)
    a += [(rv + d) & ((1 << rl) - 1) & 0xFFFF for d in (0, 1, 2 << p, (2 << p) + 1)]
    knz = int(rev(b >> p, rl - 2 - p, 1) << p != 0)
    odd = int((S - 1 - p) % 2 == 0)
    it = int(b == nb - 1)
    return dict(addr=a, n=n, rn=(1 << rl) & 0x1FFFF, knz=knz, odd=odd, it=it,
                fft=int(it and p == S - 1), p=p, b=b, S=S, nb=nb)


class Am29540:
    def __init__(self, clocked=False):
        self.clocked = clocked
        self.r = dict.fromkeys(STATE, 0)

    def latches(self, s):
        """Latch outputs: transparent while both enables are LOW."""
        g = self.r
        tl, ty = g['TLQ'], g['TYQ']
        if not self.clocked:
            if not s['TSEL_n'] and not s['TSTRB_n']:
                tl = s['TL']
            if not s['SEL_n'] and not s['STRB_n']:
                ty = s['RADIX4'] << 2 | s['PSD_n'] << 1 | s['DIT']
        return tl, ty

    def comb(self, s):
        g = self.r
        tl, ty = self.latches(s)
        x = addresses(tl, ty, g['P'], g['B'])
        a = x['addr'][s['AS']]
        if s['AS'] < 8:
            a |= g['OFFC'] & ~(x['n'] - 1) & 0xFFFF
        elif s['AS'] >= 12:
            a |= g['OFFR'] & ~(x['rn'] - 1) & 0xFFFF
        oe = 1 - s['OE_n']
        return dict(A_out=a, A_oe=oe, ODD=x['knz'] if s['AS'] >= 12 else x['odd'],
                    ITCOMP=x['it'], FFTCOMP=x['fft'], x=x, tl=tl, ty=ty)

    def outputs(self, s):
        c = self.comb(s)
        o = {k: c[k] for k in OUTS}
        if not o['A_oe']:
            o['A_out'] = None
        return o

    def clock(self, s):
        c, g = self.comb(s), self.r
        x = c['x']
        if s['I'] in (RESET, LOAD):
            g['P'] = g['B'] = 0
            if s['I'] == RESET:
                g['OFFC'] = g['OFFR'] = 0
            else:
                port = c['A_out'] if c['A_oe'] else s['A_in']
                g['OFFR' if s['AS'] >> 2 == 3 else 'OFFC'] = port
        elif s['I'] == COUNT:
            if x['b'] == x['nb'] - 1:
                g['B'] = 0
                g['P'] = 0 if x['p'] == x['S'] - 1 else x['p'] + 1
            else:
                g['B'], g['P'] = x['b'] + 1, x['p']
        if self.clocked:                # the latches as enabled registers
            if not s['TSEL_n'] and not s['TSTRB_n']:
                g['TLQ'] = s['TL']
            if not s['SEL_n'] and not s['STRB_n']:
                g['TYQ'] = s['RADIX4'] << 2 | s['PSD_n'] << 1 | s['DIT']
        else:
            g['TLQ'], g['TYQ'] = c['tl'], c['ty']

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + [self.r[k] for k in STATE]


def stim(**kw):
    s = dict(TL=0, TSEL_n=1, TSTRB_n=1, RADIX4=0, PSD_n=1, DIT=0, SEL_n=1, STRB_n=1, I=HOLD,
             AS=0, OE_n=0, A_in=0)
    s.update(kw)
    return s


def fft_through_chip(tl, radix4, dit, psd, nip, chip):
    """Run one FFT with the addresses the chip outputs; return the max error."""
    chip.step(stim(TL=tl, TSEL_n=0, TSTRB_n=0, RADIX4=radix4, PSD_n=psd, DIT=dit, SEL_n=0,
                   STRB_n=0, I=RESET))
    R, r, lg, S = geometry(tl, radix4)
    n = 1 << lg
    rng = random.Random(tl * 8 + radix4 * 4 + dit * 2 + psd)
    x = [complex(rng.random(), rng.random()) for _ in range(n)]
    want = [sum(x[m] * cmath.exp(-2j * cmath.pi * k * m / n) for m in range(n)) for k in range(n)]
    mem = list(x)
    if not psd and not nip:
        mem = [0] * n
        for i in range(n):
            mem[rev(i, S, r)] = x[i]
    flags = []
    for p in range(S):
        out = list(mem) if not nip else [None] * n
        for _ in range(n // R):
            look = {}
            for a in list(range(R)) + [4 + q for q in range(R)] + [8, 9, 10]:
                look[a] = chip.outputs(stim(AS=a))['A_out']
            o = chip.outputs(stim())
            flags.append((o['ITCOMP'], o['FFTCOMP']))
            inpl, alt = [look[q] for q in range(R)], [look[4 + q] for q in range(R)]
            rd, wr = (inpl, inpl) if not nip else ((inpl, alt) if not dit else (alt, inpl))
            w = [cmath.exp(-2j * cmath.pi * look[8 + m - 1] / 65536 if m else 0) for m in range(R)]
            v = [mem[a] for a in rd]
            if R == 2:
                v = ([v[0] + v[1] * w[1], v[0] - v[1] * w[1]] if dit else
                     [v[0] + v[1], (v[0] - v[1]) * w[1]])
            else:
                if dit:
                    v = [v[q] * w[q] for q in range(4)]
                a0, b0, c0, d0 = v
                v = [a0 + b0 + c0 + d0, a0 - 1j * b0 - c0 + 1j * d0, a0 - b0 + c0 - d0,
                     a0 + 1j * b0 - c0 - 1j * d0]
                if not dit:
                    v = [v[q] * w[q] for q in range(4)]
            for a, val in zip(wr, v):
                out[a] = val
            chip.step(stim(I=COUNT))
        mem = out
    if psd and not nip:
        mem = [mem[rev(i, S, r)] for i in range(n)]
    want_flags = [(int(k % (n // R) == n // R - 1), int(k == len(flags) - 1))
                  for k in range(len(flags))]
    return max(abs(a - b) for a, b in zip(mem, want)), flags == want_flags


def selftest():
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            if bad <= 10:
                print('selftest: %s: got %s, want %s' % (what, got, want))

    chip = Am29540()
    runs = 0
    for radix4 in (0, 1):
        for tl in range(0, 7):
            for dit in (0, 1):
                for psd in (0, 1):
                    for nip in (0, 1):
                        if nip and psd == dit:
                            continue        # non-in-place: DIF with PSD HIGH, DIT with LOW
                        err, fl = fft_through_chip(tl, radix4, dit, psd, nip, chip)
                        runs += 1
                        expect('FFT R%d TL%d dit%d psd%d nip%d' % (2 + 2 * radix4, tl, dit, psd, nip),
                               err < 1e-6 * (1 << tl), True)
                        expect('flags', fl, True)
    # Figure 4: 8 points, flags at butterflies 3, 7, 11; ODD/EVEN HIGH on the last column
    chip = Am29540()
    chip.step(stim(TL=2, TSEL_n=0, TSTRB_n=0, SEL_n=0, STRB_n=0, I=RESET))
    seq = []
    for _ in range(13):
        o = chip.outputs(stim())
        seq.append((o['ITCOMP'], o['FFTCOMP'], o['ODD']))
        chip.step(stim(I=COUNT))
    expect('figure 4 flags', [k for k, t in enumerate(seq) if t[0]], [3, 7, 11])
    expect('figure 4 fft comp', [k for k, t in enumerate(seq) if t[1]], [11])
    expect('figure 4 odd/even', [t[2] for t in seq[:12]], [1] * 4 + [0] * 4 + [1] * 4)
    expect('figure 4 wrap', seq[12], seq[0])
    # RVI flow graph (16 points, TL = 2): A addresses and KNZ per column
    chip = Am29540()
    chip.step(stim(TL=2, TSEL_n=0, TSTRB_n=0, SEL_n=0, STRB_n=0, I=RESET))
    groups, knz = [], []
    for _ in range(12):
        groups.append(tuple(chip.outputs(stim(AS=a))['A_out'] for a in (12, 13, 14, 15)))
        knz.append(chip.outputs(stim(AS=12))['ODD'])
        chip.step(stim(I=COUNT))
    expect('RVI addresses', groups,
           [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11), (12, 13, 14, 15),
            (0, 1, 4, 5), (2, 3, 6, 7), (8, 9, 12, 13), (10, 11, 14, 15),
            (0, 1, 8, 9), (2, 3, 10, 11), (4, 5, 12, 13), (6, 7, 14, 15)])
    expect('RVI KNZ', knz, [0, 1, 1, 1, 0, 0, 1, 1, 0, 0, 0, 0])
    # shading (1986 handbook): a radix-2 DIF first column weights points x and
    # x + N/2 from a symmetric half-table of N/2 + 1 points, AS 8 for x and
    # AS 11 for N - (x + N/2); 16 points, left-justified (4096 per point)
    pairs, idx = [], set()
    for b in range(8):
        x = addresses(3, 0b010, 0, b)['addr']
        w8, w11 = x[8] >> 12, x[11] >> 12
        pairs.append((x[0], w8, x[1], w11))
        idx |= {w8, w11}
    expect('shading pairs', pairs, [(k, k, k + 8, 16 - (k + 8)) for k in range(8)])
    expect('shading half-table', sorted(idx), list(range(9)))
    # offsets: RESET/LOAD ORs the port onto the unused bits, per group (Figure 2B)
    chip = Am29540()
    chip.step(stim(TL=3, TSEL_n=0, TSTRB_n=0, SEL_n=0, STRB_n=0, I=RESET))
    chip.step(stim(I=LOAD, OE_n=1, A_in=0xA5F3, AS=0))
    chip.step(stim(I=LOAD, OE_n=1, A_in=0x1234, AS=12))
    for _ in range(9):
        chip.step(stim(I=COUNT))
    expect('offset AS1', chip.outputs(stim(AS=1))['A_out'],
           0xA5F0 | addresses(3, 2, 1, 1)['addr'][1])
    expect('offset AS8 unaffected', chip.outputs(stim(AS=8))['A_out'],
           addresses(3, 2, 1, 1)['addr'][8])
    expect('offset RVI', chip.outputs(stim(AS=13))['A_out'],
           0x1220 | addresses(3, 2, 1, 1)['addr'][13])
    print('selftest: %d FFTs, %d errors' % (runs, bad))
    return 1 if bad else 0


def gen(cycles, seed, clocked=False):
    rng = random.Random(seed)
    for _ in range(cycles):
        x = rng.random()
        ins = COUNT if x < 0.92 else HOLD if x < 0.96 else RESET if x < 0.985 else LOAD
        new = ins in (RESET, LOAD) and rng.random() < 0.6 or rng.random() < 0.02
        tl = rng.choice((0, 1, 2, 3, 3, 4, 4, 5, 6, rng.randrange(16)))
        s = dict(TL=tl, TSEL_n=int(not new or rng.random() < 0.1), TSTRB_n=int(not new),
                 RADIX4=rng.randrange(2), PSD_n=rng.randrange(2), DIT=rng.randrange(2),
                 SEL_n=int(not new or rng.random() < 0.1), STRB_n=int(not new or rng.random() < 0.1),
                 I=ins, AS=rng.randrange(16), OE_n=int(rng.random() < 0.3),
                 A_in=rng.getrandbits(16))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, clocked=False, name='am29540'):
    stims = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stims) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stims), len(trace)))
        return 1
    chip = Am29540(clocked)
    bad = 0
    for n, (s, t) in enumerate(zip(stims, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s line %d: %s' % (name, n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                              for k in diff)))
    print('%s: %d cycles, %d mismatches' % (name, len(stims), bad))
    return 1 if bad else 0


def main(argv, clocked=False, name='am29540'):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]), clocked)
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], clocked, name)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
