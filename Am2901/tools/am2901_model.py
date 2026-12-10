#!/usr/bin/env python3
"""Reference model of the Am2901 four-bit slice, for checking the RTL.

Written from the Am2901B/C datasheet (docs/Am2901B-C_datasheet.pdf, AMD 1985
databook pp. 5-1..5-18) independently of the RTL. The RTL computes the flags
with the gate equations of Figure 9; this model computes them as integer
additions (see docs/datasheet-notes.md, "Flags as additions"). The selftest
checks the two formulations against each other for every input.

Usage:
    am2901_model.py selftest
    am2901_model.py gen CYCLES SEED > stim.txt        (one slice, random)
    am2901_model.py sweep SEED > stim.txt             (one slice, exhaustive ALU + every I)
    am2901_model.py check stim.txt trace.txt
    am2901_model.py cgen CYCLES SEED > stim.txt       (four-slice ripple cascade)
    am2901_model.py ccheck stim.txt trace.txt

Single-slice stimulus lines (hex): I A B D CN OE_n RAM0_in RAM3_in Q0_in Q3_in
Single-slice trace lines (hex), written by tb/tb_am2901.v:
    Y Y_OE F3 F_ZERO CN4 OVR P_n G_n RAM0_out RAM0_oe RAM3_out RAM3_oe
    Q0_out Q0_oe Q3_out Q3_oe Q RAM0 .. RAM15
Everything up to Q3_oe is sampled before the rising edge of CP; Q and the RAM
after it.

Cascade stimulus lines (hex): I A B D CN OE_n RAM0_in RAM15_in Q0_in Q15_in
    (D is 16 bits; RAM0_in/Q0_in feed the LSB slice, RAM15_in/Q15_in the MSB)
Cascade trace lines (hex), written by tb/tb_am2901_cascade.v:
    Y F_ZERO CN16 OVR F15 RAM0_out RAM0_oe RAM15_out RAM15_oe
    Q0_out Q0_oe Q15_out Q15_oe Q RAM0 .. RAM15     (Y, Q, RAM 16 bits)
"""
import random
import sys

M = 0xF

# ------------------------------------------------------------------ tables
# Figure 3: I2..0 -> (R, S)
SOURCES = {0: ('A', 'Q'), 1: ('A', 'B'), 2: ('0', 'Q'), 3: ('0', 'B'),
           4: ('0', 'A'), 5: ('D', 'A'), 6: ('D', 'Q'), 7: ('D', '0')}

# Figure 4: I5..3
FUNCS = {0: 'ADD', 1: 'SUBR', 2: 'SUBS', 3: 'OR',
         4: 'AND', 5: 'NOTRS', 6: 'EXOR', 7: 'EXNOR'}

# Figure 5: I8..6 -> (RAM load, Q load, Y,
#                     RAM0 pin, RAM3 pin, Q0 pin, Q3 pin)
# Pin entries: 'F0'/'F3'/'Q0'/'Q3' = chip drives that value; 'IN' = input
# used by the shifter; None = input, not used (the datasheet's X).
DESTS = {
    0: (None,  'F',  'F', None, None, None, None),   # QREG
    1: (None,  None, 'F', None, None, None, None),   # NOP
    2: ('F',   None, 'A', None, None, None, None),   # RAMA
    3: ('F',   None, 'F', None, None, None, None),   # RAMF
    4: ('F/2', 'Q/2', 'F', 'F0', 'IN', 'Q0', 'IN'),  # RAMQD
    5: ('F/2', None, 'F', 'F0', 'IN', 'Q0', None),   # RAMD
    6: ('2F',  '2Q', 'F', 'IN', 'F3', 'IN', 'Q3'),   # RAMQU
    7: ('2F',  None, 'F', 'IN', 'F3', None, 'Q3'),   # RAMU
}


def bit(x, n):
    return (x >> n) & 1


# ------------------------------------------------------------------ ALU
def alu(func, r, s, cn):
    """Returns F, Cn+4, OVR, P_n, G_n (pin levels; P_n and G_n active LOW).

    Figure 9's 'substitute R-bar' rows are handled by complementing the
    operand first; then every row is an addition (see datasheet-notes.md).
    """
    if func in ('SUBR', 'NOTRS', 'EXOR'):
        r = ~r & M
    if func == 'SUBS':
        s = ~s & M

    def carry4(a, b, c):        # carry out of a 4-bit add
        return (a + b + c) >> 4

    def carry3(a, b, c):        # carry into bit 3
        return ((a & 7) + (b & 7) + c) >> 3

    if func in ('ADD', 'SUBR', 'SUBS'):
        f = (r + s + cn) & M
        c4 = carry4(r, s, cn)
        ovr = carry3(r, s, cn) ^ c4
        p_n = 0 if (r | s) == M else 1            # P = AND of Pi = Ri + Si
        g_n = 1 - carry4(r, s, 0)                 # G = carry generated with Cn = 0
        return f, c4, ovr, p_n, g_n
    if func == 'OR':
        allp = 1 if (r | s) == M else 0
        c4 = (1 - allp) | cn
        return r | s, c4, c4, 0, allp
    if func in ('AND', 'NOTRS'):
        anyg = 1 if (r & s) else 0
        c4 = anyg | cn
        return r & s, c4, c4, 0, 1 - anyg
    # EXOR (R already complemented) and EXNOR
    f = ~(r ^ s) & M
    p_n = 1 if (r & s) else 0
    g_n = carry4(r, s, 1)
    c4 = 1 - carry4(r, s, 1 - cn)
    nr, ns = ~r & M, ~s & M
    ovr = carry3(nr, ns, cn) ^ carry4(nr, ns, cn)
    return f, c4, ovr, p_n, g_n


def alu_fig9(func, r, s, cn):
    """Figure 9 transcribed literally (gate equations), for the selftest."""
    if func in ('SUBR', 'NOTRS', 'EXOR'):
        r = ~r & M
    if func == 'SUBS':
        s = ~s & M
    P = [bit(r, i) | bit(s, i) for i in range(4)]
    G = [bit(r, i) & bit(s, i) for i in range(4)]
    nP = [1 - x for x in P]
    nG = [1 - x for x in G]
    C4 = (G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | P[3] & P[2] & P[1] & G[0]
          | P[3] & P[2] & P[1] & P[0] & cn)
    C3 = G[2] | P[2] & G[1] | P[2] & P[1] & G[0] | P[2] & P[1] & P[0] & cn
    allP = P[3] & P[2] & P[1] & P[0]
    anyG = G[3] | G[2] | G[1] | G[0]
    if func in ('ADD', 'SUBR', 'SUBS'):
        p_n = 1 - allP
        g_n = 1 - (G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | P[3] & P[2] & P[1] & G[0])
        return C4, C3 ^ C4, p_n, g_n
    if func == 'OR':
        c = (1 - allP) | cn
        return c, c, 0, allP
    if func in ('AND', 'NOTRS'):
        c = anyG | cn
        return c, c, 0, 1 - anyG
    p_n = anyG
    g_n = G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | allP
    c4 = 1 - (G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | allP & (G[0] | 1 - cn))
    x2 = nP[2] | nG[2] & nP[1] | nG[2] & nG[1] & nP[0] | nG[2] & nG[1] & nG[0] & cn
    x3 = (nP[3] | nG[3] & nP[2] | nG[3] & nG[2] & nP[1] | nG[3] & nG[2] & nG[1] & nP[0]
          | nG[3] & nG[2] & nG[1] & nG[0] & cn)
    return c4, x2 ^ x3, p_n, g_n


# ------------------------------------------------------------------ slice
class Slice:
    def __init__(self):
        self.ram = [0] * 16
        self.q = 0

    def comb(self, i, a, b, d, cn):
        """Combinational part of a cycle: everything visible before the edge."""
        rsel, ssel = SOURCES[i & 7]
        func = FUNCS[(i >> 3) & 7]
        dest = DESTS[(i >> 6) & 7]
        val = {'A': self.ram[a], 'B': self.ram[b], 'D': d, 'Q': self.q, '0': 0}
        r, s = val[rsel], val[ssel]
        f, c4, ovr, p_n, g_n = alu(func, r, s, cn)
        o = {'F': f, 'Y': self.ram[a] if dest[2] == 'A' else f,
             'F3': bit(f, 3), 'F_ZERO': 1 if f == 0 else 0,
             'CN4': c4, 'OVR': ovr, 'P_n': p_n, 'G_n': g_n}
        # *_out always carries the value the pin would drive; *_oe says
        # whether it does (the RTL's port convention).
        drive = {'F0': bit(f, 0), 'F3': bit(f, 3), 'Q0': bit(self.q, 0), 'Q3': bit(self.q, 3)}
        for name, pin, val in zip(('RAM0', 'RAM3', 'Q0', 'Q3'), dest[3:],
                                  ('F0', 'F3', 'Q0', 'Q3')):
            o[name + '_oe'] = 1 if pin in drive else 0
            o[name + '_out'] = drive[val]
            if pin in drive and pin != val:
                raise AssertionError('Figure 5 pin table inconsistent')
        return o

    def clock(self, i, b, f, ram0_in, ram3_in, q0_in, q3_in):
        """Rising edge of CP: RAM (B address) and Q register load."""
        ram_ld, q_ld = DESTS[(i >> 6) & 7][:2]
        new_ram = {'F': f, 'F/2': (ram3_in << 3) | (f >> 1),
                   '2F': ((f << 1) & M) | ram0_in}.get(ram_ld)
        new_q = {'F': f, 'Q/2': (q3_in << 3) | (self.q >> 1),
                 '2Q': ((self.q << 1) & M) | q0_in}.get(q_ld)
        if new_ram is not None:
            self.ram[b] = new_ram
        if new_q is not None:
            self.q = new_q


TRACE_KEYS = ('Y', 'Y_OE', 'F3', 'F_ZERO', 'CN4', 'OVR', 'P_n', 'G_n',
              'RAM0_out', 'RAM0_oe', 'RAM3_out', 'RAM3_oe',
              'Q0_out', 'Q0_oe', 'Q3_out', 'Q3_oe')


def run_slice(stim_lines):
    """Yields (inputs, expected trace fields) per stimulus line."""
    sl = Slice()
    for line in stim_lines:
        v = [int(x, 16) for x in line.split()]
        i, a, b, d, cn, oe_n, r0, r3, q0, q3 = v
        o = sl.comb(i, a, b, d, cn)
        o['Y_OE'] = 1 - oe_n
        exp = [o[k] for k in TRACE_KEYS]
        sl.clock(i, b, o['F'], r0, r3, q0, q3)
        exp += [sl.q] + sl.ram
        yield line, exp


# ------------------------------------------------------------------ cascade
N_SLICES = 4


def cascade_cycle(sl, i, a, b, d, cn, r0_in, r15_in, q0_in, q15_in):
    """One cycle of a 16-bit ripple-carry cascade. Slice 0 is the LSB."""
    outs, c = [], cn
    for k in range(N_SLICES):
        o = sl[k].comb(i, a, b, (d >> (4 * k)) & M, c)
        outs.append(o)
        c = o['CN4']
    return finish_cascade(sl, outs, i, b, r0_in, r15_in, q0_in, q15_in)


def finish_cascade(sl, outs, i, b, r0_in, r15_in, q0_in, q15_in):
    """Given each slice's combinational outputs (however its carry-in was
    produced), collect the 16-bit outputs and clock every slice.

    Shift links: slice k's RAM3/Q3 pin joins slice k+1's RAM0/Q0 pin.
    """
    f = sum(o['F'] << (4 * k) for k, o in enumerate(outs))
    y = sum(o['Y'] << (4 * k) for k, o in enumerate(outs))
    res = {'Y': y, 'F_ZERO': int(f == 0), 'CN16': outs[-1]['CN4'],
           'OVR': outs[-1]['OVR'], 'F15': outs[-1]['F3']}
    for name, k, pin in (('RAM0', 0, 'RAM0'), ('RAM15', 3, 'RAM3'),
                         ('Q0', 0, 'Q0'), ('Q15', 3, 'Q3')):
        res[name + '_oe'] = outs[k][pin + '_oe']
        res[name + '_out'] = outs[k][pin + '_out']
    for k in range(N_SLICES):
        # Value on each slice's shift-input pins: the neighbour's output, or the
        # external input at the ends.
        r0 = outs[k - 1]['RAM3_out'] if k > 0 else r0_in
        r3 = outs[k + 1]['RAM0_out'] if k < N_SLICES - 1 else r15_in
        q0 = outs[k - 1]['Q3_out'] if k > 0 else q0_in
        q3 = outs[k + 1]['Q0_out'] if k < N_SLICES - 1 else q15_in
        sl[k].clock(i, b, outs[k]['F'], r0, r3, q0, q3)
    res['Q'] = sum(s.q << (4 * k) for k, s in enumerate(sl))
    res['RAM'] = [sum(s.ram[w] << (4 * k) for k, s in enumerate(sl)) for w in range(16)]
    return res


CASCADE_KEYS = ('Y', 'F_ZERO', 'CN16', 'OVR', 'F15', 'RAM0_out', 'RAM0_oe',
                'RAM15_out', 'RAM15_oe', 'Q0_out', 'Q0_oe', 'Q15_out', 'Q15_oe')


def run_cascade(stim_lines):
    sl = [Slice() for _ in range(N_SLICES)]
    for line in stim_lines:
        i, a, b, d, cn, oe_n, r0, r15, q0, q15 = [int(x, 16) for x in line.split()]
        res = cascade_cycle(sl, i, a, b, d, cn, r0, r15, q0, q15)
        yield line, [res[k] for k in CASCADE_KEYS] + [res['Q']] + res['RAM']


# ------------------------------------------------------------------ commands
def selftest():
    fails = 0
    # 1. Integer formulation == literal Figure 9, every function and input.
    for fn in FUNCS.values():
        for r in range(16):
            for s in range(16):
                for cn in (0, 1):
                    got = alu(fn, r, s, cn)[1:]
                    want = alu_fig9(fn, r, s, cn)
                    if got != want:
                        fails += 1
                        if fails < 10:
                            print(f'fig9 mismatch {fn} R={r:x} S={s:x} Cn={cn}: {got} vs {want}')
    # 2. Arithmetic results match Figure 8 / two's complement.
    def sx(x):
        return x - 16 if x & 8 else x
    for r in range(16):
        for s in range(16):
            for cn in (0, 1):
                for fn, val in (('ADD', r + s + cn), ('SUBR', s + (~r & M) + cn),
                                ('SUBS', r + (~s & M) + cn)):
                    f, c4, ovr, _, _ = alu(fn, r, s, cn)
                    if f != val & M or c4 != val >> 4:
                        fails += 1
                        print(f'{fn} R={r} S={s} Cn={cn}: F={f} C4={c4}')
                exact = sx(r) + sx(s) + cn
                if alu('ADD', r, s, cn)[2] != int(not -8 <= exact <= 7):
                    fails += 1
                    print(f'ADD OVR R={r} S={s} Cn={cn}')
                if alu('SUBR', r, s, 1)[0] != (s - r) & M or alu('SUBS', r, s, 1)[0] != (r - s) & M:
                    fails += 1
                    print(f'SUB R={r} S={s}')
    # 2b. Every function: Cn+4 = G + P.Cn on the slice's own P and G outputs,
    #     so an Am2902 look-ahead gives the same carries as ripple carry.
    for fn in FUNCS.values():
        for r in range(16):
            for s in range(16):
                for cn in (0, 1):
                    _, c4, _, p_n, g_n = alu(fn, r, s, cn)
                    if c4 != ((1 - g_n) | (1 - p_n) & cn):
                        fails += 1
                        print(f'{fn} R={r} S={s} Cn={cn}: Cn+4 != G + P.Cn')
    # 3. Logic results match Figure 4.
    for r in range(16):
        for s in range(16):
            want = {'OR': r | s, 'AND': r & s, 'NOTRS': ~r & s & M,
                    'EXOR': r ^ s, 'EXNOR': ~(r ^ s) & M}
            for fn, w in want.items():
                if alu(fn, r, s, 0)[0] != w or alu(fn, r, s, 1)[0] != w:
                    fails += 1
                    print(f'{fn} R={r} S={s}')
    # 4. Two cascaded slices with Cn+4 -> Cn give 8-bit addition.
    for r in range(256):
        for s in range(0, 256, 7):
            lo = alu('ADD', r & M, s & M, 0)
            hi = alu('ADD', r >> 4, s >> 4, lo[1])
            if (hi[0] << 4 | lo[0]) != (r + s) & 0xFF or hi[1] != (r + s) >> 8:
                fails += 1
    if fails:
        print(f'FAIL model selftest ({fails} errors)')
        sys.exit(1)
    print('PASS model selftest (Figure 9 equations == integer form for all '
          '8 x 16 x 16 x 2 ALU inputs; arithmetic, logic and cascade checks)')


def stim_line(rng, i=None, a=None, b=None, d=None, nd=4):
    return ' '.join(f'{x:x}' for x in (
        rng.randrange(512) if i is None else i,
        rng.randrange(16) if a is None else a,
        rng.randrange(16) if b is None else b,
        rng.randrange(1 << nd) if d is None else d,
        rng.randrange(2), rng.randrange(2),
        rng.randrange(2), rng.randrange(2), rng.randrange(2), rng.randrange(2)))


def gen(cycles, seed, nd=4):
    rng = random.Random(seed)
    for _ in range(cycles):
        print(stim_line(rng, nd=nd))


def sweep(seed):
    rng = random.Random(seed)
    # Load RAM[k] = k (I = RAMF, OR, DZ: F = D | 0 -> B).
    for k in range(16):
        print(stim_line(rng, i=0o337, b=k, d=k))
    # Every ALU function with R = D and S = A over all 16 x 16 values, both
    # carries (I = NOP, fn, DA: nothing is written, RAM[A] = A).
    for fn in range(8):
        for d in range(16):
            for a in range(16):
                for cn in (0, 1):
                    f = stim_line(rng, i=0o100 | fn << 3 | 5, a=a, d=d).split()
                    f[4] = str(cn)
                    print(' '.join(f))
    # Every instruction word, four times, from random state.
    for _ in range(4):
        for i in range(512):
            print(stim_line(rng, i=i))


def check(stim_path, trace_path, runner, keys, tag):
    with open(stim_path) as fs, open(trace_path) as ft:
        stim = [l for l in fs if l.strip()]
        trace = [l for l in ft if l.strip()]
    if len(stim) != len(trace):
        print(f'FAIL: {len(stim)} stimulus lines but {len(trace)} trace lines')
        sys.exit(1)
    names = list(keys) + ['Q'] + [f'RAM{k}' for k in range(16)]
    bad = 0
    for n, ((line, exp), tline) in enumerate(zip(runner(stim), trace)):
        got = [int(x, 16) for x in tline.split()]
        if got != exp:
            bad += 1
            if bad <= 5:
                diffs = [f'{nm}: rtl {g:x} model {e:x}'
                         for nm, g, e in zip(names, got, exp) if g != e]
                print(f'cycle {n}: stim [{line.strip()}] ' + '; '.join(diffs))
    if bad:
        print(f'FAIL {tag} ({len(stim)} cycles, {bad} mismatching)')
        sys.exit(1)
    print(f'PASS {tag} ({len(stim)} cycles, 0 mismatching)')


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        selftest()
    elif cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
    elif cmd == 'sweep':
        sweep(int(argv[2]))
    elif cmd == 'check':
        check(argv[2], argv[3], run_slice, TRACE_KEYS, 'tb_am2901')
    elif cmd == 'cgen':
        gen(int(argv[2]), int(argv[3]), nd=16)
    elif cmd == 'ccheck':
        check(argv[2], argv[3], run_cascade, CASCADE_KEYS, 'tb_am2901_cascade')
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv)
