#!/usr/bin/env python3
"""Reference model of the Am2902A look-ahead carry generator.

The model is the datasheet's truth table (docs/Am2902A_1985-databook.pdf,
p5-21) transcribed row by row; the RTL uses the logic equations of p5-19, so
the two descriptions check each other.

It also runs the look-ahead cascade test: four Am2901 slices whose carries
come from an Am2902, using the Am2901 reference model (../Am2901/tools).

Usage:
    am2902_model.py selftest
    am2902_model.py vectors > vectors.txt      (all 512 input combinations)
    am2902_model.py lgen CYCLES SEED > stim.txt
    am2902_model.py lcheck stim.txt trace.txt

Vector lines (hex): CN Gi_n Pi_n  CNX CNY CNZ G_n P_n
Look-ahead stimulus and trace lines: as the Am2901 cascade test
(see Am2901/tools/am2901_model.py), with extra trace fields G_n P_n
from the Am2902 at the end of the pre-edge part.
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2901', 'tools'))
import am2901_model as m01  # noqa: E402

# ------------------------------------------------------------------ truth table
# Columns: Cn G0 P0 G1 P1 G2 P2 G3 P3 (G and P are the active-LOW pins).
# '-' marks a column the datasheet leaves blank for that output.
COLS = ('Cn', 'G0', 'P0', 'G1', 'P1', 'G2', 'P2', 'G3', 'P3')
TABLE = {
    'CNX': [('XHH------', 'L'), ('LHX------', 'L'),
            ('XLX------', 'H'), ('HXL------', 'H')],
    'CNY': [('XXXHH----', 'L'), ('XHHHX----', 'L'), ('LHXHX----', 'L'),
            ('XXXLX----', 'H'), ('XLXXL----', 'H'), ('HXLXL----', 'H')],
    'CNZ': [('XXXXXHH--', 'L'), ('XXXHHHX--', 'L'), ('XHHHXHX--', 'L'),
            ('LHXHXHX--', 'L'), ('XXXXXLX--', 'H'), ('XXXLXXL--', 'H'),
            ('XLXXLXL--', 'H'), ('HXLXLXL--', 'H')],
    'G_n': [('-X-XXXXHH', 'H'), ('-X-XXHHHX', 'H'), ('-X-HHHXHX', 'H'),
            ('-H-HXHXHX', 'H'), ('-X-XXXXLX', 'L'), ('-X-XXLXXL', 'L'),
            ('-X-LXXLXL', 'L'), ('-L-XLXLXL', 'L')],
    'P_n': [('--H-X-X-X', 'H'), ('--X-H-X-X', 'H'), ('--X-X-H-X', 'H'),
            ('--X-X-X-H', 'H'), ('--L-L-L-L', 'L')],
}
OUTS = ('CNX', 'CNY', 'CNZ', 'G_n', 'P_n')


def lookup(out, levels):
    """levels: dict column -> 0/1. Returns the output level, checking that
    every matching row agrees and that at least one row matches."""
    hits = set()
    for pattern, val in TABLE[out]:
        if all(c in 'X-' or (c == 'H') == bool(levels[col])
               for c, col in zip(pattern, COLS)):
            hits.add(val)
    if len(hits) != 1:
        raise ValueError(f'{out}: rows {"conflict" if hits else "missing"} for {levels}')
    return 1 if hits.pop() == 'H' else 0


def am2902(cn, g_n, p_n):
    """cn: 0/1; g_n, p_n: 4-bit pin vectors (bit k = slice k)."""
    lv = {'Cn': cn}
    for k in range(4):
        lv[f'G{k}'] = (g_n >> k) & 1
        lv[f'P{k}'] = (p_n >> k) & 1
    return {o: lookup(o, lv) for o in OUTS}


def all_inputs():
    for cn in (0, 1):
        for g in range(16):
            for p in range(16):
                yield cn, g, p


# ------------------------------------------------------------------ look-ahead cascade
def lookahead_cycle(sl, i, a, b, d, cn, r0_in, r15_in, q0_in, q15_in):
    """One cycle of four Am2901 slices with carries from an Am2902."""
    M = m01.M
    # Am2901 P_n and G_n never depend on the slice's Cn (Figure 9).
    pre = [sl[k].comb(i, a, b, (d >> (4 * k)) & M, 0) for k in range(4)]
    g_n = sum(pre[k]['G_n'] << k for k in range(4))
    p_n = sum(pre[k]['P_n'] << k for k in range(4))
    la = am2902(cn, g_n, p_n)
    carries = [cn, la['CNX'], la['CNY'], la['CNZ']]
    outs = [sl[k].comb(i, a, b, (d >> (4 * k)) & M, carries[k]) for k in range(4)]
    res = m01.finish_cascade(sl, outs, i, b, r0_in, r15_in, q0_in, q15_in)
    res['LA_G_n'], res['LA_P_n'] = la['G_n'], la['P_n']
    return res


LA_KEYS = m01.CASCADE_KEYS + ('LA_G_n', 'LA_P_n')


def run_lookahead(stim_lines):
    sl = [m01.Slice() for _ in range(4)]
    for line in stim_lines:
        v = [int(x, 16) for x in line.split()]
        res = lookahead_cycle(sl, *v[:5], *v[6:])
        yield line, [res[k] for k in LA_KEYS] + [res['Q']] + res['RAM']


# ------------------------------------------------------------------ commands
def selftest():
    fails = 0
    for cn, g, p in all_inputs():
        t = am2902(cn, g, p)            # raises if the table is incomplete
        # The p5-19 equations, active HIGH G and P.
        G = [1 - ((g >> k) & 1) for k in range(4)]
        P = [1 - ((p >> k) & 1) for k in range(4)]
        e = {'CNX': G[0] | P[0] & cn,
             'CNY': G[1] | P[1] & G[0] | P[1] & P[0] & cn,
             'CNZ': G[2] | P[2] & G[1] | P[2] & P[1] & G[0] | P[2] & P[1] & P[0] & cn,
             'G_n': 1 - (G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | P[3] & P[2] & P[1] & G[0]),
             'P_n': 1 - (P[3] & P[2] & P[1] & P[0])}
        if t != e:
            fails += 1
            print(f'table != equations at Cn={cn} G_n={g:04b} P_n={p:04b}: {t} vs {e}')
    # Through the look-ahead, every ALU function gives the same results and
    # flags as ripple carry (Am2901 Figure 9 keeps Cn+4 = G + P.Cn).
    rng = random.Random(1)
    for _ in range(20000):
        i = rng.randrange(8) << 3 | rng.randrange(8) | 1 << 6   # NOP dest, any function
        a, b, d, cn = rng.randrange(16), rng.randrange(16), rng.randrange(1 << 16), rng.randrange(2)
        s1 = [m01.Slice() for _ in range(4)]
        s2 = [m01.Slice() for _ in range(4)]
        for k in range(4):
            s1[k].ram = [rng.randrange(16) for _ in range(16)]
            s1[k].q = rng.randrange(16)
            s2[k].ram, s2[k].q = list(s1[k].ram), s1[k].q
        r1 = m01.cascade_cycle(s1, i, a, b, d, cn, 0, 0, 0, 0)
        r2 = lookahead_cycle(s2, i, a, b, d, cn, 0, 0, 0, 0)
        if any(r1[k] != r2[k] for k in m01.CASCADE_KEYS):
            fails += 1
    if fails:
        print(f'FAIL model selftest ({fails} errors)')
        sys.exit(1)
    print('PASS model selftest (truth table complete and equal to the equations for '
          'all 512 inputs; look-ahead == ripple for all ALU functions)')


def vectors():
    for cn, g, p in all_inputs():
        o = am2902(cn, g, p)
        print(f'{cn:x} {g:x} {p:x} ' + ' '.join(f'{o[k]:x}' for k in OUTS))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        selftest()
    elif cmd == 'vectors':
        vectors()
    elif cmd == 'lgen':
        m01.gen(int(argv[2]), int(argv[3]), nd=16)
    elif cmd == 'lcheck':
        m01.check(argv[2], argv[3], run_lookahead, LA_KEYS, 'tb_am2902_lookahead')
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv)
