#!/usr/bin/env python3
"""Reference model of the Am29112 microprogram sequencer.

Written from the Am29112 datasheet (docs/Am29112_1985-databook.pdf) at the
level of the whole sequencer, independently of the RTL's slice structure:
one chip (8-bit addresses) or two cascaded chips (16-bit addresses, lower
and upper counters). The instruction set is taken mnemonic by mnemonic from
the instruction list and the flow diagrams (pp. 6-8 to 6-12); the readings
of open points are those of docs/datasheet-notes.md.

Usage:
    am29112_model.py selftest
    am29112_model.py gen CYCLES SEED > stim.txt      (one chip)
    am29112_model.py check stim.txt trace.txt
    am29112_model.py cgen CYCLES SEED > stim.txt     (two chips)
    am29112_model.py ccheck stim.txt trace.txt

Stimulus lines (hex):
    one chip:   I MODE CC_n CCEN POL M D Y_in HOLD UINTR_n MINTR_n INTD RST CZIO_in
    two chips:  the same without CZIO_in; M is 8 bits (MSS M in 7:4), D and Y_in 16.
Trace lines (hex): Y_out Y_oe D_out D_oe MINTA_n STKERR, sampled before the
rising edge of CP, then after it: PC SP CNT DW CR INTVECT IDF. For two chips
CNT, DW and CR are the two chips' values, MSS first (CR as 3 bits each).
"""
import random
import sys

# Instruction list, opcode -> (mnemonic on PASS, mnemonic on FAIL).
OPS = {
    0: ('JZ', 'JZ'), 1: ('PUSHD', 'LDCMD'), 2: ('POP', 'POP'), 3: ('CJD', 'CJD'),
    4: ('CJSD', 'CJSD'), 5: ('CJMW', 'CJMW'), 6: ('CJSMW', 'CJSMW'), 7: ('CRTN', 'CRTN'),
    8: ('PUSHPL', 'PUSHPL'), 9: ('LDLC', 'LDLC'), 10: ('POPLC', 'POPLC'),
    11: ('RSTSP', 'LDINTV'), 12: ('RFCTU', 'RFCTL'), 13: ('RPCTU', 'RPCTL'),
    14: ('LOOP', 'LOOP'), 15: ('ENINT', 'DISINT'), 16: ('TWBL', 'TWBL'), 17: ('TWBU', 'TWBU'),
    18: ('TSTSP', 'TSTMT'), 19: ('CJDF', 'CJDF'), 20: ('CJSDF', 'CJSDF'),
    21: ('CJMWR', 'CJMWR'), 22: ('CJSMWR', 'CJSMWR'), 23: ('CJPP', 'CJPP'),
    24: ('PUSHPU', 'PUSHPU'), 25: ('LDUC', 'LDUC'), 26: ('POPUC', 'POPDW'),
    27: ('LDDW', 'LDDW'), 28: ('CJR', 'CJR'), 29: ('CJRN', 'CJRN'),
    30: ('CJSR', 'CJSR'), 31: ('CJSRN', 'CJSRN'),
}
DEPTH = 33


def condition(ccen, cc_n, pol):
    """Table 2: True for PASS."""
    table = {(0, 0, 0): 1, (0, 1, 0): 0, (0, 0, 1): 0, (0, 1, 1): 1,
             (1, 0, 0): 1, (1, 1, 0): 1, (1, 0, 1): 0, (1, 1, 1): 0}
    return table[(ccen, cc_n, pol)] == 1


class Seq:
    def __init__(self, chips=1):
        self.n = chips
        self.w = 8 * chips
        self.mask = (1 << self.w) - 1
        self.pc = 0
        self.cnt = [0] * chips          # chip 0 = LSS (lower counter)
        self.dw = [0] * chips
        self.cr = [0b111, 0b101][:chips]
        self.intvect = 0
        self.intrtn = 0
        self.mem = [0] * DEPTH
        self.sp = 0
        self.ovf = self.unf = 0
        self.idf = 1
        self.mack = self.mack_d = self.push_pend = self.uint_r = 0

    # ------------------------------------------------------------ helpers
    def chip(self, x, k):
        return (x >> (8 * k)) & 0xFF

    def tos(self):
        return self.mem[self.sp - 1] if self.sp else self.mem[0]

    def counter(self, which, ext, czio):
        """Zero status and the chips that decrement for 'lower'/'upper'."""
        if self.n == 1:
            if ext or which == 'upper':
                return czio == 1, [0] if (ext and not czio) else []
            return self.cnt[0] == 0, ([0] if self.cnt[0] else [])
        if ext:
            v = self.cnt[1] << 8 | self.cnt[0]
            if v == 0:
                return True, []
            return False, ([0, 1] if self.cnt[0] == 0 else [0])
        k = 0 if which == 'lower' else 1
        z = self.cnt[k] == 0
        return z, ([] if z else [k])

    def load_counter(self, which, ext, value):
        if ext:
            for k in range(self.n):
                self.cnt[k] = self.chip(value, k)
        elif which == 'lower':
            self.cnt[0] = value & 0xFF
        elif self.n == 2:
            self.cnt[1] = self.chip(value, 1)

    def counter_word(self):
        v = 0
        for k in range(self.n):
            v |= self.cnt[k] << (8 * k)
        return v

    # ------------------------------------------------------------ one clock
    def step(self, i, mode, cc_n, ccen, pol, m, d, y_in, hold, uintr_n, mintr_n, intd, rst, czio=0):
        cr0 = self.cr[0]
        vec = (cr0 >> 2 & 1) and self.mack or (not (cr0 >> 2 & 1)) and self.mack_d
        vec = 1 if vec else 0
        uint_now = self.uint_r and not vec and not rst
        run = not rst and not uint_now and not (mode & 2)
        ext = mode == 1
        ok = condition(ccen, cc_n, pol)
        name = OPS[i][0 if ok else 1]
        pc = self.pc

        y = pc
        pops = pushes = 0
        push_v = pc
        sp_clear = d_oe = 0
        ld = None            # (which counter, value)
        dec = []
        new_dw = new_cr = new_intv = None
        idf = self.idf
        ireset = False

        if rst:
            y = 0
        elif uint_now:
            y = self.intvect
            idf = 1
        elif run:
            mw = d
            mwr = d
            for k in range(self.n):
                if self.cr[k] >> 1 & 1:
                    mw = (mw & ~(0xF << (8 * k))) | (((m >> (4 * k)) & 0xF) << (8 * k))
                    mwr += ((m >> (4 * k)) & 0xF) << (8 * k)
            mwr &= self.mask
            disp = 0
            for k in range(self.n):
                width = min(self.dw[k], 8)
                low = self.chip(d, k) & ((1 << width) - 1)
                if name in ('CJRN', 'CJSRN'):
                    low |= 0xFF & ~((1 << width) - 1)
                disp |= low << (8 * k)
            rel = (pc + disp) & self.mask
            space = DEPTH - self.sp

            if name == 'JZ':
                y, sp_clear, ireset = 0, 1, True
            elif name == 'PUSHD':
                pushes, push_v = 1, d
            elif name == 'LDCMD':
                new_cr = [self.chip(d, k) & 7 for k in range(self.n)]
            elif name == 'POP':
                pops, d_oe = 1, int(ok)
            elif name in ('CJD', 'CJSD'):
                if ok:
                    y, pushes = d, int(name == 'CJSD')
            elif name in ('CJMW', 'CJSMW'):
                if ok:
                    y, pushes = mw, int(name == 'CJSMW')
            elif name == 'CRTN':
                if ok:
                    y, pops = self.tos(), 1
            elif name in ('PUSHPL', 'PUSHPU'):
                pushes = 1
                if ok:
                    ld = ('lower' if name == 'PUSHPL' else 'upper', d)
            elif name in ('LDLC', 'LDUC'):
                ld = ('lower' if name == 'LDLC' else 'upper', d)
                if ok:
                    pushes, push_v = 1, self.counter_word()
            elif name in ('POPLC', 'POPUC'):
                pops = 1
                ld = ('lower' if name == 'POPLC' else 'upper', self.tos())
            elif name == 'POPDW':
                pops = 1
                new_dw = [self.chip(self.tos(), k) & 0xF for k in range(self.n)]
            elif name == 'RSTSP':
                sp_clear = 1
            elif name == 'LDINTV':
                new_intv = d
            elif name in ('RFCTU', 'RFCTL', 'RPCTU', 'RPCTL'):
                zero, dec = self.counter('upper' if name.endswith('U') else 'lower', ext, czio)
                if name.startswith('RF'):
                    if zero:
                        pops = 1
                    else:
                        y = self.tos()
                elif not zero:
                    y = d
            elif name == 'LOOP':
                if ok:
                    pops = 1
                else:
                    y = self.tos()
            elif name == 'ENINT':
                idf = 0
            elif name == 'DISINT':
                idf = 1
            elif name in ('TWBL', 'TWBU'):
                zero, dec = self.counter('lower' if name == 'TWBL' else 'upper', ext, czio)
                if ok:
                    pops = 1
                elif not zero:
                    y = self.tos()
                else:
                    y, pops = d, 1
            elif name == 'TSTSP':
                if space < (d & 0x3F):
                    y, pops = self.tos(), 1
            elif name == 'TSTMT':
                if self.sp:
                    y = d
            elif name in ('CJDF', 'CJSDF'):
                pops = 1
                pushes = int(name == 'CJSDF')
                y = d if ok else self.tos()
            elif name in ('CJMWR', 'CJSMWR'):
                if ok:
                    y, pushes = mwr, int(name == 'CJSMWR')
            elif name == 'CJPP':
                if ok:
                    y, pops = d, 1
            elif name == 'LDDW':
                new_dw = [self.chip(d, k) & 0xF for k in range(self.n)]
                if ok:
                    pushes = 1
                    push_v = 0
                    for k in range(self.n):
                        push_v |= self.dw[k] << (8 * k)
            elif name in ('CJR', 'CJRN', 'CJSR', 'CJSRN'):
                if ok:
                    y, pushes = rel, int(name.startswith('CJS'))

        # Outputs before the edge.
        out = {'Y_out': y, 'Y_oe': int(not hold and not vec), 'D_out': self.tos(),
               'D_oe': d_oe, 'MINTA_n': 1 - self.mack, 'STKERR': int(self.ovf or self.unf)}

        # ---------------------------------------------------- clock edge
        space_before = DEPTH - self.sp
        if self.push_pend:                       # interrupt return address
            pops, pushes, push_v = 0, 1, self.intrtn
        if not rst:
            if pops:
                if self.sp == 0:
                    self.unf = 1
                else:
                    self.sp -= 1
            if pops:
                self.ovf = 0
            if pushes:
                if self.sp == DEPTH:
                    self.mem[DEPTH - 1] = push_v & self.mask
                    self.ovf = 1
                else:
                    self.mem[self.sp] = push_v & self.mask
                    self.sp += 1
                self.unf = 0
            if sp_clear:
                self.sp = 0
        ybus = y_in if (vec and not hold) else y
        self.pc = (ybus + (0 if hold else 1)) & self.mask
        self.intrtn = y
        if ld is not None:
            self.load_counter(ld[0], ext, ld[1])
        for k in dec:
            self.cnt[k] = (self.cnt[k] - 1) & 0xFF
        if new_dw is not None:
            self.dw = new_dw
        if new_intv is not None:
            self.intvect = new_intv
        if rst or ireset:
            self.cr = [0b111, 0b101][:self.n]
        elif new_cr is not None:
            self.cr = new_cr
        if rst:
            self.sp = 0
            self.ovf = self.unf = 0
            self.idf = 1
            self.mack = self.mack_d = self.push_pend = self.uint_r = 0
        else:
            self.idf = idf
            allow = not mintr_n and not intd and not idf and not ireset and \
                ((cr0 & 1) == 0 or space_before >= 5)
            old_mack = self.mack
            self.mack = int(allow)
            self.mack_d = int(old_mack and not ireset)
            self.push_pend = int(vec and not ireset)
            self.uint_r = int(not ireset and (not uintr_n or (self.uint_r and vec)))
        out.update({'PC': self.pc, 'SP': self.sp, 'CNT': self.counter_word_hilo(),
                    'DW': self.dw_word(), 'CR': self.cr_word(), 'INTVECT': self.intvect,
                    'IDF': self.idf})
        return out

    def counter_word_hilo(self):
        return self.counter_word()

    def dw_word(self):
        v = 0
        for k in range(self.n):
            v |= self.dw[k] << (8 * k)
        return v

    def cr_word(self):
        v = 0
        for k in range(self.n):
            v |= self.cr[k] << (3 * k)
        return v


KEYS = ('Y_out', 'Y_oe', 'D_out', 'D_oe', 'MINTA_n', 'STKERR',
        'PC', 'SP', 'CNT', 'DW', 'CR', 'INTVECT', 'IDF')


def selftest():
    errs = 0

    def expect(what, got, want):
        nonlocal errs
        if got != want:
            errs += 1
            print('selftest: %s: got %x want %x' % (what, got, want))

    P = dict(cc_n=0, ccen=1, pol=0)      # forced PASS
    F = dict(cc_n=0, ccen=1, pol=1)      # forced FAIL

    def run(s, i, cond, d=0, m=0, mode=0, **kw):
        a = dict(i=i, mode=mode, m=m, d=d, y_in=0, hold=0, uintr_n=1, mintr_n=1,
                 intd=0, rst=0, czio=1)
        a.update(cond)
        a.update(kw)
        return s.step(**a)

    # Table 2 rows.
    for (ccen, cc_n, pol), want in {(0, 0, 0): 1, (0, 1, 0): 0, (0, 0, 1): 0, (0, 1, 1): 1,
                                    (1, 0, 0): 1, (1, 1, 0): 1, (1, 0, 1): 0,
                                    (1, 1, 1): 0}.items():
        expect('Table 2', int(condition(ccen, cc_n, pol)), want)

    # Flow diagram examples, one chip.
    s = Seq(1)
    run(s, 0, P, rst=1)
    s.pc = 0xA3                                     # CJMW at A2, D = B6, M = 2 -> B2
    expect('CJMW', run(s, 5, P, d=0xB6, m=2)['Y_out'], 0xB2)
    s.pc = 0xA3                                     # CJMWR at A2 -> B8
    expect('CJMWR', run(s, 21, P, d=0xB6, m=2)['Y_out'], 0xB8)
    run(s, 27, F, d=8)                              # DW = 8
    s.pc = 0x4D                                     # CJR at 4C, D = 2 -> 4F
    expect('CJR', run(s, 28, P, d=2)['Y_out'], 0x4F)
    s.pc = 0x4C                                     # CJRN at 4B, D = -2 -> 4A
    expect('CJRN', run(s, 29, P, d=0xFE)['Y_out'], 0x4A)
    run(s, 27, F, d=3)                              # DW = 3: D = 0xFA -> 2 / -6
    s.pc = 0x4D
    expect('CJR DW3', run(s, 28, P, d=0xFA)['Y_out'], 0x4F)
    s.pc = 0x4D
    expect('CJRN DW3', run(s, 29, P, d=0xFA)['Y_out'], 0x47)
    # Repeat loop with count 7: 8 iterations (loop text).
    s = Seq(1)
    run(s, 0, P, rst=1)
    s.pc = 0x23
    run(s, 8, P, d=7)                               # PUSHPL at 22: push 23, counter 7
    loops = 0
    while True:
        s.pc = 0x28                                 # RFCTL at 27
        o = run(s, 12, F)
        loops += 1
        if o['Y_out'] != 0x23:
            break
    expect('RFCTL iterations', loops, 8)
    expect('RFCTL exit', o['Y_out'], 0x28)
    expect('RFCTL pop', s.sp, 0)
    # Stack: 33 deep, overflow keeps SP and sets STKERR, pop clears it.
    for k in range(34):
        run(s, 1, P, d=k)
    expect('SP full', s.sp, 33)
    expect('STKERR', run(s, 3, F)['STKERR'], 1)
    expect('TOS overwritten', s.tos(), 33)
    run(s, 2, F)
    expect('STKERR cleared', run(s, 3, F)['STKERR'], 0)
    # Two chips, extended mode: 16-bit counter 0x0100 decrements to 0x00FF.
    s = Seq(2)
    run(s, 0, P, rst=1)
    run(s, 9, F, d=0x0100, mode=1)
    run(s, 13, F, d=0x1234, mode=1)
    expect('16-bit decrement', s.counter_word(), 0x00FF)
    print('selftest: %d errors' % errs)
    return 1 if errs else 0


def gen(cycles, seed, chips):
    rng = random.Random(seed)
    w = 8 * chips
    top = (1 << w) - 1
    lines = []
    phase = 'mix'
    for n in range(cycles):
        if n % 200 == 0:
            phase = rng.choice(['mix', 'mix', 'push', 'pop', 'loop', 'int'])
        if phase == 'push':
            i = rng.choice([1, 4, 6, 8, 9, 22, 24, 25, 27, 30, 31] + list(range(32)))
        elif phase == 'pop':
            i = rng.choice([2, 7, 10, 12, 14, 16, 17, 19, 23, 26] + list(range(32)))
        elif phase == 'loop':
            i = rng.choice([8, 9, 12, 13, 16, 17, 24, 25, 14] + list(range(32)))
        else:
            i = rng.randrange(32)
        if i == 0 and rng.random() < 0.8:
            i = 3
        mode = rng.choice([0, 0, 0, 0, 1, 2, 3]) if rng.random() < 0.3 else 0
        if rng.random() < 0.5:
            ccen, cc_n, pol = 1, 0, rng.randrange(2)
        else:
            ccen, cc_n, pol = 0, rng.randrange(2), rng.randrange(2)
        d = rng.randrange(top + 1)
        if rng.random() < 0.3:
            d &= 0x0303 & top                       # small counts
        if chips == 2:
            if i == 1:                              # keep CR(0), CR(2) equal in both
                d = (d & 0xF8FF) | ((d & 0x5) << 8) | (d & 0x200)
            if i == 18:                             # same space request in both
                d = (d & 0xC0FF) | ((d & 0x3F) << 8)
        m = rng.randrange(1 << (4 * chips))
        y_in = rng.randrange(top + 1)
        hold = int(rng.random() < 0.03)
        uintr_n = int(rng.random() > (0.02 if phase == 'int' else 0.003))
        mintr_n = int(rng.random() > (0.3 if phase in ('int', 'push') else 0.03))
        if phase == 'push' and rng.random() < 0.05:
            i, ccen, cc_n, pol = 15, 1, 0, 0        # ENINT, so deep stacks meet requests
        intd = int(rng.random() < 0.2)
        rst = int(n == 0 or rng.random() < 0.002)
        f = [i, mode, cc_n, ccen, pol, m, d, y_in, hold, uintr_n, mintr_n, intd, rst]
        if chips == 1:
            f.append(rng.randrange(2))
        lines.append(' '.join('%x' % x for x in f))
    print('\n'.join(lines))


def hexval(x):
    try:
        return int(x, 16)
    except ValueError:
        return -1


def check(stim_path, trace_path, chips):
    with open(stim_path) as fh:
        stim = [ln for ln in fh if ln.strip()]
    with open(trace_path) as fh:
        trace = [ln for ln in fh if ln.strip()]
    tag = 'am29112' if chips == 1 else 'am29112 cascade'
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (tag, len(stim), len(trace)))
        return 1
    s = Seq(chips)
    bad = 0
    for n, (st, tl) in enumerate(zip(stim, trace)):
        want = s.step(*[int(x, 16) for x in st.split()])
        got = dict(zip(KEYS, [hexval(x) for x in tl.split()]))
        if not want['D_oe']:
            want['D_out'] = got['D_out'] = 0        # D_out only matters when driven
        diff = [k for k in KEYS if want[k] != got[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s cycle %d: %s   stim: %s' % (tag, n, ', '.join(
                    '%s want %x got %s' % (k, want[k], 'X' if got[k] < 0 else '%x' % got[k])
                    for k in diff), st.strip()))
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
