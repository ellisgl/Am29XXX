#!/usr/bin/env python3
"""Reference model of the Am29117: the Am29116 model with a separate D port.

The datasheet says the Am29117's "architecture and instruction set are
identical to the Am29116's except for the I/O bus structure". So this runs
the Am29116 model (../../Am29116/tools/am29116_model.py, written from the
Am29116 tables) with its data latch fed from the D port: the Am29116 model
reads its latch from Yin when OEy is HIGH, so D goes in as Yin with OEy HIGH,
whatever the Am29117's OEy pin does. The Am29117 instruction tables were
compared with the Am29116's (docs/datasheet-notes.md).

Usage:
    am29117_model.py selftest
    am29117_model.py gen CYCLES SEED > stim.txt
    am29117_model.py sweep SEED > stim.txt
    am29117_model.py check stim.txt trace.txt

Stimulus lines (hex): I IEN_n SRE_n DLE OEy_n OEt D Tin
Trace lines (hex): Yout Y_oe CT Tout ACC STATUS DLATCH RAM0 .. RAM31
Yout, Y_oe, CT and Tout are sampled before the rising edge; the rest after.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', '..', 'Am29116', 'tools'))
import am29116_model as base  # noqa: E402


def check(stim_path, trace_path):
    m = base.Am29116()
    errors = 0
    cycle = -1
    with open(stim_path) as fs, open(trace_path) as ft:
        for cycle, (sl, tl) in enumerate(zip(fs, ft)):
            i, ien_n, sre_n, dle, oey_n, oet, d, tin = (int(x, 16) for x in sl.split())
            t = [int(x, 16) for x in tl.split()]
            r_y, r_yoe, r_ct, r_t, r_acc, r_st, r_d, r_ram = (t[0], t[1], t[2], t[3], t[4],
                                                              t[5], t[6], t[7:39])
            instr = m.held if m.phase2 else i
            # D port into the latch: the base model's Yin with OEy HIGH.
            y, ct, tout = m.step(i, ien_n, sre_n, dle, 1, oet, d, tin)
            got = dict(Y=r_y, Y_oe=r_yoe, CT=r_ct, T=r_t, ACC=r_acc, ST=r_st, D=r_d)
            exp = dict(Y=r_y if y is None else y, Y_oe=1 - oey_n, CT=ct, T=tout, ACC=m.acc,
                       ST=m.st, D=m.dheld)
            bad = [k for k in exp if exp[k] != got[k]]
            bad += ['R%d' % k for k in range(32) if r_ram[k] != m.ram[k]]
            if bad:
                errors += 1
                if errors <= 10:
                    print('cycle %d: instr %04x %s mismatch %s' % (cycle, instr, base.DECODE[instr], bad))
                    for k in [k for k in bad if k in exp]:
                        print('   %s: expected %x got %x' % (k, exp[k], got[k]))
                m.acc, m.st, m.dheld, m.ram = r_acc, r_st, r_d, list(r_ram)
    print('%s tb_am29117 (%d cycles, %d mismatching)' % ('FAIL' if errors else 'PASS',
                                                         cycle + 1, errors))
    return errors == 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'selftest':
        counts = base.selftest()
        print('PASS model selftest (%d defined encodings)' % sum(counts.values()))
    elif cmd == 'gen':
        base.gen(int(sys.argv[2]), int(sys.argv[3]))      # same line format: Yin becomes D
    elif cmd == 'sweep':
        base.gen(0, int(sys.argv[2]), sweep=True)
    elif cmd == 'check':
        sys.exit(0 if check(sys.argv[2], sys.argv[3]) else 1)
    else:
        sys.exit(__doc__)
