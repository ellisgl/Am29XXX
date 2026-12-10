#!/usr/bin/env python3
"""Reference model of the Am29C101 16-bit microprocessor slice.

Written from the Am29C101 datasheet (docs/Am29C101_datasheet_Apr87.pdf),
independently of the RTL:
  * Tables 1, 2 and 3 (source operands, ALU functions, destinations) as data;
  * Table 4's arithmetic (R plus S plus Cn, S minus R as S + R-bar + Cn, ...);
  * Table 7's flags, built bit by bit from its definitions
    (Pi = Ri + Si, Gi = Ri Si, G = G15 + P15 G14 + ..., C16, C15), with the
    logic functions' P and G held HIGH and Cn+16 and OVR LOW.
The selftest replays Tables 5 and 6 entry by entry.

The model is parameterised by width, so the same machine checks one slice
(16 bits) and the four-slice, Am2902 look-ahead cascade (64 bits).

Usage:
    am29101_model.py selftest
    am29101_model.py gen CYCLES SEED > stim.txt      (one slice)
    am29101_model.py check stim.txt trace.txt
    am29101_model.py cgen CYCLES SEED > stim.txt     (four slices, 64 bits)
    am29101_model.py ccheck stim.txt trace.txt

Stimulus lines (hex): I A B D CN OE_n RAM0_in RAMmsb_in Q0_in Qmsb_in
Trace lines (hex), sampled before the rising edge of CP, then the state after:
    Y Y_OE Fmsb F_ZERO CNout OVR P_n G_n RAM0_out RAM0_oe RAMmsb_out RAMmsb_oe
    Q0_out Q0_oe Qmsb_out Qmsb_oe | Q RAM0 .. RAM15
  For the cascade, CNout/OVR/Fmsb come from the top slice, P_n/G_n from the
  Am2902, F_ZERO is the wired AND of the slices' open-drain outputs.
"""
import random
import sys

# Table 1: I2 I1 I0 -> (R, S)
TABLE1 = {0: ('A', 'Q'), 1: ('A', 'B'), 2: ('0', 'Q'), 3: ('0', 'B'),
          4: ('0', 'A'), 5: ('D', 'A'), 6: ('D', 'Q'), 7: ('D', '0')}
# Table 2: I5 I4 I3 -> mnemonic
TABLE2 = {0: 'ADD', 1: 'SUBR', 2: 'SUBS', 3: 'OR', 4: 'AND', 5: 'NOTRS', 6: 'EXOR', 7: 'EXNOR'}
ARITH = ('ADD', 'SUBR', 'SUBS')
# Table 3: I8 I7 I6 -> (RAM shift, RAM load, Q shift, Q load, Y,
#                       RAM0, RAMmsb, Q0, Qmsb)   'X' = pin is an input
TABLE3 = {
    0: (None,   None,  None,   'F',  'F', 'X',  'X',  'X',  'X'),    # QREG
    1: (None,   None,  None,   None, 'F', 'X',  'X',  'X',  'X'),    # NOP
    2: (None,   'F',   None,   None, 'A', 'X',  'X',  'X',  'X'),    # RAMA
    3: (None,   'F',   None,   None, 'F', 'X',  'X',  'X',  'X'),    # RAMF
    4: ('DOWN', 'F/2', 'DOWN', 'Q/2', 'F', 'F0', 'IN', 'Q0', 'IN'),  # RAMQD
    5: ('DOWN', 'F/2', None,   None, 'F', 'F0', 'IN', 'Q0', 'X'),    # RAMD
    6: ('UP',   '2F',  'UP',   '2Q', 'F', 'IN', 'Fmsb', 'IN', 'Qmsb'),  # RAMQU
    7: ('UP',   '2F',  None,   None, 'F', 'IN', 'Fmsb', 'X',  'Qmsb'),  # RAMU
}
# Table 3's Qmsb column for code 7 is "X" on the chip: the Q15 pin's output is
# enabled for both up shifts (the pin description says "octal 6 or 7").


def bit(x, n):
    return (x >> n) & 1


def alu(w, fn, r, s, cn):
    """Table 2/4 function and Table 7 flags for a w-bit ALU."""
    m = (1 << w) - 1
    name = TABLE2[fn]
    if name in ARITH:
        # Table 7: substitute R-bar for R (S minus R), S-bar for S (R minus S).
        rr = (~r & m) if name == 'SUBR' else r
        ss = (~s & m) if name == 'SUBS' else s
        p = [bit(rr, i) | bit(ss, i) for i in range(w)]
        g = [bit(rr, i) & bit(ss, i) for i in range(w)]
        c = [cn]
        for i in range(w):
            c.append(g[i] | (p[i] & c[i]))
        f = 0
        for i in range(w):
            f |= (bit(rr, i) ^ bit(ss, i) ^ c[i]) << i
        G = 0
        for i in range(w):                     # G = G15 + P15 G14 + ... + P1..15 G0
            term = g[i]
            for j in range(i + 1, w):
                term &= p[j]
            G |= term
        P = int(all(p))
        return f, {'CNout': c[w], 'OVR': c[w] ^ c[w - 1], 'P_n': 1 - P, 'G_n': 1 - G}
    f = {'OR': r | s, 'AND': r & s, 'NOTRS': ~r & s, 'EXOR': r ^ s, 'EXNOR': ~(r ^ s)}[name] & m
    return f, {'CNout': 0, 'OVR': 0, 'P_n': 1, 'G_n': 1}


class Slice:
    def __init__(self, w=16):
        self.w = w
        self.ram = [0] * 16
        self.q = 0

    def step(self, i, a, b, d, cn, oe_n, ram0_in, rammsb_in, q0_in, qmsb_in):
        w, m = self.w, (1 << self.w) - 1
        src, fn, dst = i & 7, (i >> 3) & 7, (i >> 6) & 7
        ops = {'A': self.ram[a], 'B': self.ram[b], 'D': d, 'Q': self.q, '0': 0}
        rn, sn = TABLE1[src]
        f, o = alu(w, fn, ops[rn], ops[sn], cn)
        ram_shift, ram_load, q_shift, q_load, y, p_r0, p_rm, p_q0, p_qm = TABLE3[dst]
        o['Y'] = ops['A'] if y == 'A' else f
        o['Y_OE'] = 1 - oe_n
        o['Fmsb'] = bit(f, w - 1)
        o['F_ZERO'] = int(f == 0)
        o['RAM0_oe'], o['RAMmsb_oe'] = int(p_r0 != 'X' and p_r0 != 'IN'), int(p_rm not in ('X', 'IN'))
        o['Q0_oe'], o['Qmsb_oe'] = int(p_q0 not in ('X', 'IN')), int(p_qm not in ('X', 'IN'))
        o['RAM0_out'], o['RAMmsb_out'] = bit(f, 0), bit(f, w - 1)
        o['Q0_out'], o['Qmsb_out'] = bit(self.q, 0), bit(self.q, w - 1)
        # Clock edge.
        if ram_load == 'F':
            self.ram[b] = f
        elif ram_load == 'F/2':
            self.ram[b] = (f >> 1) | (rammsb_in << (w - 1))
        elif ram_load == '2F':
            self.ram[b] = ((f << 1) & m) | ram0_in
        if q_load == 'F':
            self.q = f
        elif q_load == 'Q/2':
            self.q = (self.q >> 1) | (qmsb_in << (w - 1))
        elif q_load == '2Q':
            self.q = ((self.q << 1) & m) | q0_in
        o['Q'] = self.q
        for k in range(16):
            o['RAM%d' % k] = self.ram[k]
        return o


KEYS = ('Y', 'Y_OE', 'Fmsb', 'F_ZERO', 'CNout', 'OVR', 'P_n', 'G_n',
        'RAM0_out', 'RAM0_oe', 'RAMmsb_out', 'RAMmsb_oe', 'Q0_out', 'Q0_oe',
        'Qmsb_out', 'Qmsb_oe', 'Q') + tuple('RAM%d' % k for k in range(16))

# Table 6 (arithmetic): octal I5I4I3 I2I1I0 -> (Cn=L, Cn=H) expressions.
TABLE6 = {
    '00': ('A+Q', 'A+Q+1'), '01': ('A+B', 'A+B+1'), '05': ('D+A', 'D+A+1'),
    '06': ('D+Q', 'D+Q+1'), '02': ('Q', 'Q+1'), '03': ('B', 'B+1'), '04': ('A', 'A+1'),
    '07': ('D', 'D+1'), '12': ('Q-1', 'Q'), '13': ('B-1', 'B'), '14': ('A-1', 'A'),
    '27': ('D-1', 'D'), '22': ('-Q-1', '-Q'), '23': ('-B-1', '-B'), '24': ('-A-1', '-A'),
    '17': ('-D-1', '-D'), '10': ('Q-A-1', 'Q-A'), '11': ('B-A-1', 'B-A'),
    '15': ('A-D-1', 'A-D'), '16': ('Q-D-1', 'Q-D'), '20': ('A-Q-1', 'A-Q'),
    '21': ('A-B-1', 'A-B'), '25': ('D-A-1', 'D-A'), '26': ('D-Q-1', 'D-Q'),
}
# Table 5 (logic), with ~ for the bars and ^ for EX-OR.
TABLE5 = {
    '40': 'A&Q', '41': 'A&B', '45': 'D&A', '46': 'D&Q',
    '30': 'A|Q', '31': 'A|B', '35': 'D|A', '36': 'D|Q',
    '60': 'A^Q', '61': 'A^B', '65': 'D^A', '66': 'D^Q',
    '70': '~(A^Q)', '71': '~(A^B)', '75': '~(D^A)', '76': '~(D^Q)',
    '72': '~Q', '73': '~B', '74': '~A', '77': '~D',
    '62': 'Q', '63': 'B', '64': 'A', '67': 'D',
    '32': 'Q', '33': 'B', '34': 'A', '37': 'D',
    '42': '0', '43': '0', '44': '0', '47': '0',
    '50': '~A&Q', '51': '~A&B', '55': '~D&A', '56': '~D&Q',
}


def selftest():
    errs = 0
    rng = random.Random(3)
    m = 0xFFFF
    for _ in range(300):
        env = {'A': rng.randrange(1 << 16), 'B': rng.randrange(1 << 16),
               'D': rng.randrange(1 << 16), 'Q': rng.randrange(1 << 16)}
        ops = dict(env, **{'0': 0})
        for code, exprs in TABLE6.items():
            fn, src = int(code[0]), int(code[1])
            rn, sn = TABLE1[src]
            for cn in (0, 1):
                f, _ = alu(16, fn, ops[rn], ops[sn], cn)
                want = eval(exprs[cn], {}, env) & m
                if f != want:
                    errs += 1
                    if errs < 10:
                        print('selftest: Table 6 %s Cn=%d: %x want %x' % (code, cn, f, want))
        for code, expr in TABLE5.items():
            fn, src = int(code[0]), int(code[1])
            rn, sn = TABLE1[src]
            f, fl = alu(16, fn, ops[rn], ops[sn], rng.randrange(2))
            want = eval(expr, {}, env) & m
            if f != want or fl != {'CNout': 0, 'OVR': 0, 'P_n': 1, 'G_n': 1}:
                errs += 1
                if errs < 10:
                    print('selftest: Table 5 %s: %x want %x' % (code, f, want))
    # Look-ahead composition: four 16-bit G/P combined as an Am2902 would must
    # equal the 64-bit G/P and carry.
    for _ in range(2000):
        fn = rng.choice([0, 1, 2])
        r, s, cn = rng.randrange(1 << 64), rng.randrange(1 << 64), rng.randrange(2)
        f64, fl64 = alu(64, fn, r, s, cn)
        c, gs, ps = cn, [], []
        f = 0
        for k in range(4):
            fk, fl = alu(16, fn, (r >> 16 * k) & m, (s >> 16 * k) & m, c)
            f |= fk << (16 * k)
            gs.append(1 - fl['G_n']); ps.append(1 - fl['P_n'])
            c = gs[-1] | (ps[-1] & c)
        G = gs[3] | ps[3] & gs[2] | ps[3] & ps[2] & gs[1] | ps[3] & ps[2] & ps[1] & gs[0]
        if f != f64 or c != fl64['CNout'] or G != 1 - fl64['G_n'] or (ps == [1] * 4) != (fl64['P_n'] == 0):
            errs += 1
            if errs < 10:
                print('selftest: look-ahead composition fn %d' % fn)
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, w):
    rng = random.Random(seed)
    top = (1 << w) - 1
    for _ in range(cycles):
        d = rng.choice([rng.randrange(top + 1), 0, top, 1 << (w - 1), top >> 1])
        print('%x %x %x %x %x %x %x %x %x %x' % (
            rng.randrange(512), rng.randrange(16), rng.randrange(16), d, rng.randrange(2),
            int(rng.random() < 0.2), rng.randrange(2), rng.randrange(2), rng.randrange(2),
            rng.randrange(2)))


def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1


def check(stim_path, trace_path, w):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am29101' if w == 16 else 'am29101 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    sl = Slice(w)
    bad = 0
    for n, (s, tl) in enumerate(zip(stim, trace)):
        want = sl.step(*[int(x, 16) for x in s.split()])
        got = dict(zip(KEYS, [hexval(x) for x in tl.replace('|', ' ').split()]))
        diff = [k for k in KEYS if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                k = diff[0]
                print('%s cycle %d: %s want %x got %s   stim: %s' % (
                    tag, n, k, want[k], 'X' if got[k] < 0 else '%x' % got[k], s.strip()))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd in ('gen', 'cgen'):
        gen(int(argv[2]), int(argv[3]), 16 if cmd == 'gen' else 64)
        return 0
    if cmd in ('check', 'ccheck'):
        return check(argv[2], argv[3], 16 if cmd == 'check' else 64)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
