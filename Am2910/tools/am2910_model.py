#!/usr/bin/env python3
"""Reference model of the Am2910A microprogram controller, for checking the RTL.

The model is driven by the datasheet's Table of Instructions
(docs/Am2910A_1985-databook.pdf, p5-170), transcribed as data, independently
of the RTL's case statement. Decisions where the datasheet is silent follow
docs/datasheet-notes.md.

Usage:
    am2910_model.py selftest
    am2910_model.py gen CYCLES SEED [DEPTH] > stim.txt
    am2910_model.py sweep SEED [DEPTH] > stim.txt
    am2910_model.py check stim.txt trace.txt [DEPTH]

DEPTH is the stack depth: 9 for the Am2910A (default), 5 for the Am2910.

Stimulus lines (hex): I CC_n CCEN_n RLD_n CI OE_n D
Trace lines (hex), written by tb/tb_am2910.v:
    Y Y_OE FULL_n PL_n MAP_n VECT_n  UPC R SP STACK0 .. STACK(DEPTH-1)
Y to VECT_n are sampled before the rising edge of CP; the rest after it.
"""
import random
import sys

W = 0xFFF

# ------------------------------------------------------------------ table
# Table of Instructions, p5-170. Each entry: (fail Y, fail stack, pass Y,
# pass stack, reg/cntr, enable). Instructions 8, 9 and 15 have one row for
# register/counter != 0 and one for = 0. 'NOTE1' is the table's Note 1:
# "If CCEN = L and CC = H, hold; else load."
TABLE = {
    0:  ('JZ',   ('0',  'CLEAR', '0',  'CLEAR', 'HOLD',  'PL')),
    1:  ('CJS',  ('PC', 'HOLD',  'D',  'PUSH',  'HOLD',  'PL')),
    2:  ('JMAP', ('D',  'HOLD',  'D',  'HOLD',  'HOLD',  'MAP')),
    3:  ('CJP',  ('PC', 'HOLD',  'D',  'HOLD',  'HOLD',  'PL')),
    4:  ('PUSH', ('PC', 'PUSH',  'PC', 'PUSH',  'NOTE1', 'PL')),
    5:  ('JSRP', ('R',  'PUSH',  'D',  'PUSH',  'HOLD',  'PL')),
    6:  ('CJV',  ('PC', 'HOLD',  'D',  'HOLD',  'HOLD',  'VECT')),
    7:  ('JRP',  ('R',  'HOLD',  'D',  'HOLD',  'HOLD',  'PL')),
    8:  ('RFCT', {'nz': ('F',  'HOLD', 'F',  'HOLD', 'DEC',  'PL'),
                  'z':  ('PC', 'POP',  'PC', 'POP',  'HOLD', 'PL')}),
    9:  ('RPCT', {'nz': ('D',  'HOLD', 'D',  'HOLD', 'DEC',  'PL'),
                  'z':  ('PC', 'HOLD', 'PC', 'HOLD', 'HOLD', 'PL')}),
    10: ('CRTN', ('PC', 'HOLD',  'F',  'POP',   'HOLD',  'PL')),
    11: ('CJPP', ('PC', 'HOLD',  'D',  'POP',   'HOLD',  'PL')),
    12: ('LDCT', ('PC', 'HOLD',  'PC', 'HOLD',  'LOAD',  'PL')),
    13: ('LOOP', ('F',  'HOLD',  'PC', 'POP',   'HOLD',  'PL')),
    14: ('CONT', ('PC', 'HOLD',  'PC', 'HOLD',  'HOLD',  'PL')),
    15: ('TWB',  {'nz': ('F',  'HOLD', 'PC', 'POP',  'DEC',  'PL'),
                  'z':  ('D',  'POP',  'PC', 'POP',  'HOLD', 'PL')}),
}


class Am2910:
    def __init__(self, depth=9):
        self.depth = depth
        self.upc = 0
        self.r = 0
        self.sp = 0                    # number of words on the stack
        self.stack = [0] * depth       # stack[sp-1] is the top

    def top(self):
        # Empty stack: the datasheet says the data is undefined; the replica
        # reads the bottom word (datasheet-notes.md, decision 3).
        return self.stack[self.sp - 1] if self.sp else self.stack[0]

    def decode(self, i, cc_n, ccen_n):
        row = TABLE[i][1]
        if isinstance(row, dict):
            row = row['z' if self.r == 0 else 'nz']
        passed = ccen_n == 1 or cc_n == 0
        y_src, stk = (row[2], row[3]) if passed else (row[0], row[1])
        rc = row[4]
        if rc == 'NOTE1':
            rc = 'LOAD' if passed else 'HOLD'
        return y_src, stk, rc, row[5]

    def comb(self, i, cc_n, ccen_n, d):
        y_src, _, _, en = self.decode(i, cc_n, ccen_n)
        y = {'0': 0, 'PC': self.upc, 'D': d, 'R': self.r, 'F': self.top()}[y_src]
        return {'Y': y, 'FULL_n': 0 if self.sp == self.depth else 1,
                'PL_n': 0 if en == 'PL' else 1, 'MAP_n': 0 if en == 'MAP' else 1,
                'VECT_n': 0 if en == 'VECT' else 1}

    def clock(self, i, cc_n, ccen_n, rld_n, ci, d, y):
        _, stk, rc, _ = self.decode(i, cc_n, ccen_n)
        if rld_n == 0:
            rc = 'LOAD'                # RLD overrides HOLD and DEC
        if stk == 'PUSH':
            if self.sp < self.depth:
                self.stack[self.sp] = self.upc
                self.sp += 1
            else:                      # full: overwrite the top, SP unchanged
                self.stack[self.depth - 1] = self.upc
        elif stk == 'POP':
            self.sp = max(self.sp - 1, 0)
        elif stk == 'CLEAR':
            self.sp = 0
        if rc == 'LOAD':
            self.r = d
        elif rc == 'DEC':
            self.r = (self.r - 1) & W
        self.upc = (y + ci) & W


def run(stim_lines, depth):
    m = Am2910(depth)
    for line in stim_lines:
        i, cc_n, ccen_n, rld_n, ci, oe_n, d = [int(x, 16) for x in line.split()]
        o = m.comb(i, cc_n, ccen_n, d)
        exp = [o['Y'], 1 - oe_n, o['FULL_n'], o['PL_n'], o['MAP_n'], o['VECT_n']]
        m.clock(i, cc_n, ccen_n, rld_n, ci, d, o['Y'])
        exp += [m.upc, m.r, m.sp] + m.stack
        yield line, exp


# ------------------------------------------------------------------ commands
def selftest():
    fails = 0

    def expect(cond, msg):
        nonlocal fails
        if not cond:
            fails += 1
            print('selftest:', msg)

    # Datasheet worked examples (CI = 1, CCEN_n = 0).
    m = Am2910()
    m.upc = 53                                         # word 52 in the pipeline
    y = m.comb(1, 0, 0, 90)['Y']                       # CJS 90, test passes
    expect(y == 90, 'CJS pass goes to D')
    m.clock(1, 0, 0, 1, 1, 90, y)
    expect(m.sp == 1 and m.top() == 53 and m.upc == 91, 'CJS pushes return address 53')
    y = m.comb(10, 0, 0, 0)['Y']                       # CRTN, pass
    expect(y == 53, 'CRTN returns to 53')
    m.clock(10, 0, 0, 1, 1, 0, y)
    expect(m.sp == 0 and m.upc == 54, 'CRTN pops')

    # Loop with PUSH + RFCT runs the body N + 1 times (p5-168).
    m = Am2910()
    m.upc = 51
    y = m.comb(4, 0, 1, 3)['Y']                        # PUSH, CCEN_n = H forces pass: load 3
    m.clock(4, 0, 1, 1, 1, 3, y)
    expect(m.r == 3 and m.top() == 51, 'PUSH loads counter and pushes 51')
    visits = 0
    for _ in range(20):
        visits += 1                                    # body is the RFCT word itself
        y = m.comb(8, 1, 0, 0)['Y']
        m.clock(8, 1, 0, 1, 1, 0, y)
        if m.sp == 0:
            break
    expect(visits == 4, f'RFCT loop with N=3 ran {visits} times, want N+1 = 4')

    # Stack full and overflow (Am2910A: nine words).
    m = Am2910()
    for k in range(9):
        m.upc = 100 + k
        m.clock(4, 1, 0, 1, 1, 0, m.comb(4, 1, 0, 0)['Y'])
    expect(m.comb(14, 0, 0, 0)['FULL_n'] == 0 and m.sp == 9, 'FULL after nine pushes')
    m.upc = 999
    m.clock(4, 1, 0, 1, 1, 0, 999)
    expect(m.sp == 9 and m.top() == 999 and m.stack[7] == 107, 'push onto full overwrites top')
    # Exactly one enable is LOW for every instruction and condition.
    for i in range(16):
        for cc in (0, 1):
            for ccen in (0, 1):
                o = Am2910().comb(i, cc, ccen, 0)
                expect(o['PL_n'] + o['MAP_n'] + o['VECT_n'] == 2, f'one enable for I={i}')
    if fails:
        print(f'FAIL model selftest ({fails} errors)')
        sys.exit(1)
    print('PASS model selftest (datasheet examples: CJS/CRTN, PUSH+RFCT N+1 loop, '
          'stack full/overwrite, one enable per instruction)')


def line(i, cc_n, ccen_n, rld_n, ci, oe_n, d):
    return f'{i:x} {cc_n:x} {ccen_n:x} {rld_n:x} {ci:x} {oe_n:x} {d:x}'


def rand_d(rng):
    # Small values often, so loop counters reach zero.
    return rng.randrange(4) if rng.random() < 0.5 else rng.randrange(W + 1)


def gen(cycles, seed):
    rng = random.Random(seed)
    phases = [
        list(range(16)),                               # uniform
        [1, 4, 5, 4, 1, 5, 14, 3, 7, 12, 10, 11],      # push-heavy: fill the stack
        [4, 8, 9, 15, 12, 13, 8, 9, 15, 14],           # counter loops
    ]
    n = 0
    while n < cycles:
        ops = rng.choice(phases)
        for _ in range(rng.randrange(20, 200)):
            if n >= cycles:
                break
            print(line(rng.choice(ops), rng.randrange(2), rng.randrange(2),
                       1 if rng.random() < 0.85 else 0, 1 if rng.random() < 0.9 else 0,
                       rng.randrange(2), rand_d(rng)))
            n += 1


def sweep(seed, depth):
    """Every instruction x CC_n x CCEN_n x RLD_n x CI, with the counter zero
    and non-zero, from an empty, part-full and full stack."""
    rng = random.Random(seed)
    for fill in (0, 1, depth // 2, depth - 1, depth):
        for rzero in (0, 1):
            for i in range(16):
                for cc in (0, 1):
                    for ccen in (0, 1):
                        for rld in (0, 1):
                            for ci in (0, 1):
                                print(line(0, 0, 0, 1, 1, 0, 0))            # JZ: empty
                                for k in range(fill):                       # CJS forced: push
                                    print(line(1, 1, 1, 1, 1, 0, rng.randrange(W + 1)))
                                print(line(12, 0, 0, 1, 1, 0, 0 if rzero else rng.randrange(1, W + 1)))
                                print(line(i, cc, ccen, rld, ci, rng.randrange(2), rng.randrange(W + 1)))


def check(stim_path, trace_path, depth):
    with open(stim_path) as fs, open(trace_path) as ft:
        stim = [l for l in fs if l.strip()]
        trace = [l for l in ft if l.strip()]
    if len(stim) != len(trace):
        print(f'FAIL: {len(stim)} stimulus lines but {len(trace)} trace lines')
        sys.exit(1)
    names = ['Y', 'Y_OE', 'FULL_n', 'PL_n', 'MAP_n', 'VECT_n', 'UPC', 'R', 'SP'] + \
            [f'STACK{k}' for k in range(depth)]
    bad = 0
    for n, ((ln, exp), tl) in enumerate(zip(run(stim, depth), trace)):
        got = [int(x, 16) for x in tl.split()]
        if got != exp:
            bad += 1
            if bad <= 5:
                diffs = [f'{nm}: rtl {g:x} model {e:x}' for nm, g, e in zip(names, got, exp) if g != e]
                print(f'cycle {n}: stim [{ln.strip()}] ' + '; '.join(diffs))
    if bad:
        print(f'FAIL tb_am2910 depth {depth} ({len(stim)} cycles, {bad} mismatching)')
        sys.exit(1)
    print(f'PASS tb_am2910 depth {depth} ({len(stim)} cycles, 0 mismatching)')


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        selftest()
    elif cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
    elif cmd == 'sweep':
        sweep(int(argv[2]), int(argv[3]) if len(argv) > 3 else 9)
    elif cmd == 'check':
        check(argv[2], argv[3], int(argv[4]) if len(argv) > 4 else 9)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv)
