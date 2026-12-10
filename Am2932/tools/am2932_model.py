#!/usr/bin/env python3
"""Reference model of the Am2932 program control unit / push-pop stack.

The RTL maps each Am2932 instruction onto an Am2930 instruction. This model
does not use that map: it transcribes the Am2932's own Table I (datasheet
p. 5-261) cell by cell and runs it on the table-driven engine of
../../Am2930/tools/am2930_model.py, so a wrong entry in the RTL's map shows
up as a mismatch.

Usage:
    am2932_model.py selftest
    am2932_model.py gen CYCLES SEED > stim.txt       (one slice)
    am2932_model.py check stim.txt trace.txt
    am2932_model.py cgen CYCLES SEED > stim.txt      (four slices, 16 bits)
    am2932_model.py ccheck stim.txt trace.txt

Stimulus lines (hex): I D CN CI                      (D 4 or 16 bits)
Trace lines (hex), written by tb/tb_am2932.v:
    Y Y_oe CN4 CI4 FULL_n PC R DEPTH RAM1 .. RAM17
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am2930', 'tools'))
import am2930_model as core  # noqa: E402

# Table I. Columns as in the Am2930 model: mnemonic, Y, PC, R, R, RAM, SP.
# The Am2932 has no RE pin, so both R columns hold the one R column.
TABLE_I = {
    0:  ('PRST', '0',       '0+Ci',       '-',  '-',  '-',  'RESET'),
    1:  ('PSUS', 'Z',       '-',          '-',  '-',  '-',  '-'),
    2:  ('PSHD', 'PC',      'PC+Ci',      '-',  '-',  'D',  'SP+1'),
    3:  ('POPS', 'S',       'PC+Ci',      '-',  '-',  '-',  'SP-1'),
    4:  ('FPC',  'PC',      'PC+Ci',      '-',  '-',  '-',  '-'),
    5:  ('JMPD', 'D',       'D+Ci',       '-',  '-',  '-',  '-'),
    6:  ('PSHP', 'PC',      'PC+Ci',      '-',  '-',  'PC', 'SP+1'),
    7:  ('RTS',  'S',       'S+Ci',       '-',  '-',  '-',  'SP-1'),
    8:  ('FR',   'R',       'PC+Ci',      '-',  '-',  '-',  '-'),
    9:  ('FPR',  'PC+R+Cn', 'PC+Ci',      '-',  '-',  '-',  '-'),
    10: ('FPLR', 'PC',      'PC+Ci',      'PC', 'PC', '-',  '-'),
    11: ('JMPR', 'R',       'R+Ci',       '-',  '-',  '-',  '-'),
    12: ('JPPR', 'PC+R+Cn', 'PC+R+Cn+Ci', '-',  '-',  '-',  '-'),
    13: ('JSBR', 'R',       'R+Ci',       '-',  '-',  'PC', 'SP+1'),
    14: ('JSPR', 'PC+R+Cn', 'PC+R+Cn+Ci', '-',  '-',  'PC', 'SP+1'),
    15: ('PLDR', 'PC',      'PC+Ci',      'D',  'D',  '-',  '-'),
}

KEYS = ('Y', 'Y_oe', 'CN4', 'CI4', 'FULL_n', 'PC', 'R', 'DEPTH') + \
       tuple('RAM%d' % k for k in range(1, core.DEPTH + 1))


def step(m, line):
    i, d, cn, ci = [int(x, 16) for x in line.split()]
    # No CC (never a conditional), IEN LOW, no RE, outputs enabled.
    return m.cycle(i, 0, 0, 1, 0, d, cn, ci)


def selftest():
    errs = 0
    for i, row in TABLE_I.items():
        _, yexpr, pcexpr, _, _, ram, spop = row
        if (ram != '-') != (spop == 'SP+1'):
            errs += 1; print('selftest: row %d RAM/SP disagree' % i)
    m = core.PCU(4, TABLE_I)
    for k in range(core.DEPTH + 1):
        o = step(m, '2 %x 0 1' % (k & 15))                   # PUSH D
        if (o['FULL_n'] == 0) != (k >= core.DEPTH - 1):
            errs += 1; print('selftest: FULL at push %d' % k)
    for k in reversed(range(core.DEPTH)):
        o = step(m, '7 0 0 0')                               # RTS
        if o['Y'] != k & 15:
            errs += 1; print('selftest: RTS %d gave %x' % (k, o['Y']))
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, nbits):
    rng = random.Random(seed)
    top = (1 << nbits) - 1
    bias = 0.5
    for n in range(cycles):
        if n % 400 == 0:
            bias = rng.choice([0.2, 0.5, 0.8])
        r = rng.random()
        if r < 0.01:
            i = 0
        elif r < 0.4:
            i = rng.choice([2, 6, 13, 14] if rng.random() < bias else [3, 7])
        else:
            i = rng.randrange(1, 16)
        d = top if rng.random() < 0.1 else rng.randrange(top + 1)
        print('%x %x %x %x' % (i, d, rng.randrange(2), int(rng.random() < 0.8)))


def check(stim_path, trace_path, nbits):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am2932' if nbits == 4 else 'am2932 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    m = core.PCU(nbits, TABLE_I)
    bad = 0
    for n, (sl, tl) in enumerate(zip(stim, trace)):
        want = step(m, sl)
        got = dict(zip(KEYS, [core.hexval(x) for x in tl.split()]))
        keys = [k for k in KEYS if not k.startswith('RAM')] + \
               ['RAM%d' % k for k in range(1, want['DEPTH'] + 1)]
        diff = [k for k in keys if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                g = got[diff[0]]
                print('%s cycle %d: %s want %x got %s   stim: %s' % (
                    tag, n, diff[0], want[diff[0]], 'X' if g < 0 else '%x' % g, sl.strip()))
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
