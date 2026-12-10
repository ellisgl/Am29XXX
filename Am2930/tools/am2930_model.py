#!/usr/bin/env python3
"""Reference model of the Am2930 program control unit, for checking the RTL.

Written from the Am2930 datasheet (docs/Am2930_1985-databook.pdf, AMD 1985
databook pp. 5-245..5-256) independently of the RTL. The RTL decodes the
instruction into multiplexer selects. This model is driven by Table 1
transcribed cell by cell (below), with the adder operands parsed out of the
Y column, and keeps the stack as a Python list.

Usage:
    am2930_model.py selftest
    am2930_model.py gen CYCLES SEED > stim.txt       (one slice)
    am2930_model.py check stim.txt trace.txt
    am2930_model.py cgen CYCLES SEED > stim.txt      (four slices, 16 bits)
    am2930_model.py ccheck stim.txt trace.txt

Stimulus lines (hex): I CC_n IEN_n RE_n OE_n D CN CI    (D 4 or 16 bits)
Trace lines (hex), written by tb/tb_am2930.v:
    Y Y_oe CN4 G_n P_n CI4 EMPTY_n FULL_n PC R DEPTH RAM1 .. RAM17
  Y .. FULL_n are sampled before the rising edge of CP; the rest after it.
  For the cascade, CN4/CI4 come from the top slice and G_n/P_n are 4-bit
  fields, one bit per slice. Only RAM words below DEPTH are compared.
"""
import random
import sys

DEPTH = 17

# Table 1. Columns: mnemonic, Y, PC, R if RE LOW, R if RE HIGH, RAM, SP.
# '-' = no change. 'Z' = outputs off. '0' = zero.
# Two cells are datasheet misprints and are corrected here:
#   FRD (4): Y printed "P + D + Cn"; the instruction is FETCH R + D.
#   JSPD (26): SP printed "SP + 3"; every other JSB row has SP + 1.
TABLE1 = {
    0:  ('PRST', '0',       '0+Ci',       'D',       '-',       '-',    'RESET'),
    1:  ('FPC',  'PC',      'PC+Ci',      'D',       '-',       '-',    '-'),
    2:  ('FR',   'R',       'PC+Ci',      'D',       '-',       '-',    '-'),
    3:  ('FD',   'D',       'PC+Ci',      'D',       '-',       '-',    '-'),
    4:  ('FRD',  'R+D+Cn',  'PC+Ci',      'D',       '-',       '-',    '-'),   # misprint fixed
    5:  ('FPD',  'PC+D+Cn', 'PC+Ci',      'D',       '-',       '-',    '-'),
    6:  ('FPR',  'PC+R+Cn', 'PC+Ci',      'D',       '-',       '-',    '-'),
    7:  ('FSD',  'S+D+Cn',  'PC+Ci',      'D',       '-',       '-',    '-'),
    8:  ('FPLR', 'PC',      'PC+Ci',      'PC',      'PC',      '-',    '-'),
    9:  ('FRDR', 'R+D+Cn',  'PC+Ci',      'R+D+Cn',  'R+D+Cn',  '-',    '-'),
    10: ('PLDR', 'PC',      'PC+Ci',      'D',       'D',       '-',    '-'),
    11: ('PSHP', 'PC',      'PC+Ci',      'D',       '-',       'PC',   'SP+1'),
    12: ('PSHD', 'PC',      'PC+Ci',      'D',       '-',       'D',    'SP+1'),
    13: ('POPS', 'S',       'PC+Ci',      'D',       '-',       '-',    'SP-1'),
    14: ('POPP', 'PC',      'PC+Ci',      'D',       '-',       '-',    'SP-1'),
    15: ('PHLD', 'PC',      '-',          'D',       '-',       '-',    '-'),
    16: ('JMPR', 'R',       'R+Ci',       'D',       '-',       '-',    '-'),
    17: ('JMPD', 'D',       'D+Ci',       'D',       '-',       '-',    '-'),
    18: ('JMPZ', '0',       '0+Ci',       'D',       '-',       '-',    '-'),
    19: ('JPRD', 'R+D+Cn',  'R+D+Cn+Ci',  'D',       '-',       '-',    '-'),
    20: ('JPPD', 'PC+D+Cn', 'PC+D+Cn+Ci', 'D',       '-',       '-',    '-'),
    21: ('JPPR', 'PC+R+Cn', 'PC+R+Cn+Ci', 'D',       '-',       '-',    '-'),
    22: ('JSBR', 'R',       'R+Ci',       'D',       '-',       'PC',   'SP+1'),
    23: ('JSBD', 'D',       'D+Ci',       'D',       '-',       'PC',   'SP+1'),
    24: ('JSBZ', '0',       '0+Ci',       'D',       '-',       'PC',   'SP+1'),
    25: ('JSRD', 'R+D+Cn',  'R+D+Cn+Ci',  'D',       '-',       'PC',   'SP+1'),
    26: ('JSPD', 'PC+D+Cn', 'PC+D+Cn+Ci', 'D',       '-',       'PC',   'SP+1'),  # misprint fixed
    27: ('JSPR', 'PC+R+Cn', 'PC+R+Cn+Ci', 'D',       '-',       'PC',   'SP+1'),
    28: ('RTS',  'S',       'S+Ci',       'D',       '-',       '-',    'SP-1'),
    29: ('RTSD', 'S+D+Cn',  'S+D+Cn+Ci',  'D',       '-',       '-',    'SP-1'),
    30: ('CHLD', 'PC',      '-',          'D',       '-',       '-',    '-'),
    31: ('PSUS', 'Z',       '-',          'D',       '-',       '-',    '-'),
}
FAIL = TABLE1[1]          # conditional instruction with CC HIGH: FETCH PC
# With IEN HIGH (Table 1, first row) only R changes, under RE.


class PCU:
    def __init__(self, nbits=4, table=None):
        self.table = TABLE1 if table is None else table   # the Am2932 passes its own
        self.n = nbits
        self.mask = (1 << nbits) - 1
        self.pc = 0
        self.r = 0
        self.stack = []            # bottom .. top
        self.ram = [0] * (DEPTH + 1)   # mirror of locations 1..17, for the trace

    def operands(self, yexpr, v):
        """The adder's A and B for a Y entry, and whether Cn is used."""
        if yexpr in ('Z',):
            yexpr = 'PC'           # Suspend: outputs off, adder as Hold
        terms = [t for t in yexpr.split('+') if t != 'Cn']
        vals = [v[t] for t in terms] + [0]
        return vals[0], vals[1], 'Cn' in yexpr

    def cycle(self, i, cc_n, ien_n, re_n, oe_n, d, cn, ci):
        row = FAIL if (i >= 16 and cc_n) else self.table[i]
        _, yexpr, pcexpr, r_l, r_h, ram, spop = row
        s = self.stack[-1] if self.stack else 0
        v = {'PC': self.pc, 'R': self.r, 'D': d, 'S': s, '0': 0}
        a, b, use_cn = self.operands(yexpr, v)
        cin = cn if use_cn else 0
        total = a + b + cin
        y = total & self.mask
        o = dict(Y=y, Y_oe=int(not oe_n and yexpr != 'Z'), CN4=total >> self.n)
        # Per-slice G and P (active LOW), one bit per 4-bit slice.
        g_n = p_n = 0
        for k in range(self.n // 4):
            an, bn = (a >> 4 * k) & 15, (b >> 4 * k) & 15
            g_n |= int(not ((an + bn) >> 4)) << k
            p_n |= int((an | bn) != 15) << k
        o['G_n'], o['P_n'] = g_n, p_n
        # Incrementer: the PC column is "<adder input> + Ci", or '-' (Ci inhibited).
        if pcexpr == '-':
            inc_in, ci_eff = self.pc, 0
        else:
            base = pcexpr[:-3]                       # strip '+Ci'
            inc_in = y if base not in ('PC',) else self.pc
            ci_eff = ci
        inc = inc_in + ci_eff
        o['CI4'] = inc >> self.n
        push = ram != '-'
        o['EMPTY_n'] = int(len(self.stack) != 0)
        o['FULL_n'] = int(not (len(self.stack) == DEPTH or
                               (len(self.stack) == DEPTH - 1 and push)))
        # Clock edge.
        if ien_n:
            if not re_n:
                self.r = d
        else:
            rexpr = r_l if not re_n else r_h
            old_pc = self.pc
            if rexpr == 'D':
                self.r = d
            elif rexpr == 'PC':
                self.r = old_pc
            elif rexpr == 'R+D+Cn':
                self.r = y
            self.pc = inc & self.mask
            if spop == 'RESET':
                self.stack = []
            elif spop == 'SP+1' and len(self.stack) < DEPTH:
                self.stack.append(old_pc if ram == 'PC' else d)
                self.ram[len(self.stack)] = self.stack[-1]
            elif spop == 'SP-1' and self.stack:
                self.stack.pop()
        o.update(PC=self.pc, R=self.r, DEPTH=len(self.stack))
        for k in range(1, DEPTH + 1):
            o['RAM%d' % k] = self.ram[k]
        return o


KEYS = ('Y', 'Y_oe', 'CN4', 'G_n', 'P_n', 'CI4', 'EMPTY_n', 'FULL_n', 'PC', 'R', 'DEPTH') + \
       tuple('RAM%d' % k for k in range(1, DEPTH + 1))


def selftest():
    errs = 0
    # Table rows are internally consistent: the PC column of every jump is
    # "<Y> + Ci", every push and only pushes write RAM, etc.
    for i, row in TABLE1.items():
        _, yexpr, pcexpr, _, _, ram, spop = row
        if i >= 16 and pcexpr not in ('-',) and pcexpr != yexpr + '+Ci':
            errs += 1; print('selftest: row %d PC is not Y + Ci' % i)
        if (ram != '-') != (spop == 'SP+1'):
            errs += 1; print('selftest: row %d RAM/SP disagree' % i)
    # A stack walk: 17 pushes fill it (FULL during the 17th), an 18th is
    # ignored, then 17 returns come back in order.
    m = PCU()
    for k in range(DEPTH + 1):
        o = m.cycle(12, 1, 0, 1, 0, k & 15, 0, 1)            # PUSH D
        if (o['FULL_n'] == 0) != (k >= DEPTH - 1):
            errs += 1; print('selftest: FULL at push %d' % k)
    for k in reversed(range(DEPTH)):
        o = m.cycle(28, 0, 0, 1, 0, 0, 0, 0)                 # RTS
        if o['Y'] != k & 15:
            errs += 1; print('selftest: RTS %d gave %x' % (k, o['Y']))
    if m.cycle(1, 0, 0, 1, 0, 0, 0, 0)['EMPTY_n'] != 0:
        errs += 1; print('selftest: not empty after the pops')
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, nbits):
    rng = random.Random(seed)
    top = (1 << nbits) - 1
    depth_bias = 0.5
    for n in range(cycles):
        if n % 400 == 0:
            depth_bias = rng.choice([0.2, 0.5, 0.8])          # drift the stack up or down
        r = rng.random()
        if r < 0.01:
            i = 0
        elif r < 0.35:
            pushes = [11, 12, 22, 23, 24, 25, 26, 27]
            pops = [13, 14, 28, 29]
            i = rng.choice(pushes if rng.random() < depth_bias else pops)
        else:
            i = rng.randrange(1, 32)
        d = rng.randrange(top + 1)
        if rng.random() < 0.1:
            d = top                                            # exercise carries
        v = [i, rng.randrange(2), int(rng.random() < 0.1), int(rng.random() < 0.5),
             int(rng.random() < 0.15), d, rng.randrange(2), int(rng.random() < 0.8)]
        print(' '.join('%x' % x for x in v))


def hexval(x):
    """A trace field; X or Z from the simulator reads as -1 (a mismatch)."""
    try:
        return int(x, 16)
    except ValueError:
        return -1


def check(stim_path, trace_path, nbits):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am2930' if nbits == 4 else 'am2930 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    m = PCU(nbits)
    bad = 0
    for n, (sl, tl) in enumerate(zip(stim, trace)):
        want = m.cycle(*[int(x, 16) for x in sl.split()])
        got = dict(zip(KEYS, [hexval(x) for x in tl.split()]))
        live = ['RAM%d' % k for k in range(1, want['DEPTH'] + 1)]
        keys = [k for k in KEYS if not k.startswith('RAM')] + live
        diff = [k for k in keys if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s cycle %d: %s want %x got %s   stim: %s' % (
                    tag, n, diff[0], want[diff[0]],
                    'X' if got[diff[0]] < 0 else '%x' % got[diff[0]], sl.strip()))
    print('%s: %d cycles, %d mismatches' % (tag, len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd in ('gen', 'cgen'):
        gen(int(argv[2]), int(argv[3]), 4 if cmd == 'gen' else 16)
        return 0
    if cmd in ('check', 'ccheck'):
        return check(argv[2], argv[3], 4 if cmd == 'check' else 16)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
