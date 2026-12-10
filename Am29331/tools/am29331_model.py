#!/usr/bin/env python3
"""Reference model for the Am29331 16-bit microprogram sequencer, written
from the datasheet (AMD 1988 data book, pp. 3-1..3-35): Tables 1 and 2, the
test-condition table, and the text on the stack, counter, comparison,
reset, interrupts, hold and master/slave operation.

Values that the datasheet calls undefined (an item popped from an empty
stack) are None here, propagate as None, and are not checked.

  selftest                      directed checks (FOR/END FOR, interrupts, ...)
  gen N SEED / check STIM TRACE one chip, master or slave, with bus contention
  cgen N SEED / ccheck ...      a master/slave pair (faults injected into the
                                slave's test inputs)

Stimulus (hex): I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED SLAVE FORCE
                INTA_x AF_x EQ_x
  D, Y, INTA_x, AF_x, EQ_x are the values other devices put on those pins;
  FORCE (bit 0 Y, 1 D, 2 INTA, 3 A-FULL, 4 EQUAL) puts them there even while
  the chip drives the pin (contention). Without FORCE a driven pin carries
  the chip's own value.
Trace (hex): Y Y_oe Dout D_oe INTA_n INTA_oe AFULL AF_oe EQUAL EQ_oe ERROR
             then, after the clock edge, AR C SP TOS
cgen stimulus: I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED FAULT
ccheck trace:  the master's 11 outputs, then the slave's ERROR
"""
import random
import sys

MASK = 0xFFFF
NOPUSH = 'none'   # plan value: no push (a pushed value may itself be None)
STACK_DEPTH = 33

# Instructions that do not use the stack (allowed in the cycle after an
# interrupt is accepted, when the return address is pushed).
NO_STACK = [0x20, 0x24, 0x28, 0x30, 0x32, 0x3C, 0x3D, 0x3E, 0x3F]


def test_mux(s, t):
    """The test-condition table: 0-B are T0-T11; C-F are made by the test
    logic from T8 (C), T9 (N), T10 (V), T11 (Z)."""
    b = [(t >> i) & 1 for i in range(12)]
    if s < 12:
        return b[s]
    c, n, v, z = b[8], b[9], b[10], b[11]
    return [c | z, (1 - c) | z, n ^ v, (n ^ v) | z][s - 12]


def add(a, b):
    return None if a is None or b is None else (a + b) & MASK


def neq(a, b):
    return None if a is None or b is None else int(a != b)


class Seq:
    def __init__(self, slave=False):
        self.slave = slave
        self.ar = 0
        self.irar = 0
        self.cnt = 0
        self.sp = 0
        self.items = []         # defined stack items, bottom first
        self.r = 0
        self.comp_en = 0
        self.pending = 0        # interrupt accepted last cycle: push IRAR now

    def tos(self):
        return self.items[-1] if self.items else None

    def outputs(self, s):
        """Combinational outputs for stimulus s (pins as other devices drive
        them, s['Y'], s['D'], ...). Returns (out, plan) where plan holds what
        the clock edge does."""
        hold, rst, slave = s['HOLD'], not s['RST_n'], self.slave
        inst = 0x30 if s['FC'] else s['I']
        int_acc = s['INTR'] and s['INTEN'] and not rst and not hold
        inc = add(self.ar, 0 if s['CIN_n'] else 1)
        tos = self.tos()

        en = dict(Y=not hold and not int_acc, D=s['OED'] and not rst and not hold,
                  INTA=not hold, AF=not hold, EQ=not hold)
        oe = {k: (v and not slave) for k, v in en.items()}
        dout = tos if (inst == 0x34 and not rst) else self.sp
        force = s['FORCE']

        def pin(k, bit, own, ext):
            return own if (oe[k] and not (force >> bit) & 1) else ext

        dpin = pin('D', 1, dout, s['D'])

        # Instruction decode (Tables 1 and 2)
        cls, op = inst >> 4, inst & 15
        test = test_mux(s['S'], s['T'])
        cond = ((test | (inst >> 5)) ^ ((inst >> 4) & 1)) & 1
        y = inc
        push = NOPUSH
        pop = False
        cnt = self.cnt
        dec = add(self.cnt, MASK)
        c_is_1 = None if self.cnt is None else self.cnt == 1
        dpin_ = dpin
        dm = None if dpin_ is None else (dpin_ & 0xFFF0) | ((s['M'] >> (4 * (dpin_ & 3))) & 15)
        comp = None                     # None: no change; else (R, enable)
        reset_sp = False
        tos_new = NOPUSH                # Swap: TOS <- C
        if cls < 3:
            if op < 12:
                tgt = [dpin_, s['A'], dm][op >> 2]
                k = op & 3
                if k == 0:
                    if cond:
                        y = tgt
                elif k == 1:
                    if cond:
                        y, push = tgt, inc
                elif k == 2:
                    if cond:
                        y, pop = tgt, True
                else:
                    cnt = dec
                    if cond and c_is_1 is None:
                        y = None
                    elif cond and not c_is_1:
                        y = tgt
            elif op == 12:
                if cond:
                    y = tos
                else:
                    pop = True
            elif op == 13:
                if cond:
                    y, pop, push = tos, True, inc
            elif op == 14:
                if cond:
                    y, pop = tos, True
            else:
                cnt = dec
                if cond and c_is_1 is None:
                    y = None
                    pop = None
                elif cond and not c_is_1:
                    y = tos
                else:
                    pop = True
        else:
            if op == 1:
                push, cnt = inc, dpin_
            elif op == 2:
                cnt = dec
            elif op == 3:
                push = inc
            elif op == 4:
                pop = True
            elif op == 5:
                push = dpin_
            elif op == 6:
                reset_sp = True
            elif op == 7:
                push, cnt = inc, s['A']
            elif op == 8:
                pop, cnt = True, tos
            elif op == 9:
                push = self.cnt
            elif op == 10:
                tos_new, cnt = self.cnt, tos
            elif op == 11:
                push, cnt = self.cnt, dpin_
            elif op == 12:
                cnt = dpin_
            elif op == 13:
                cnt = s['A']
            elif op == 14:
                comp = (dpin_, 1)
            elif op == 15:
                comp = (self.r, 0)
        if rst:
            y = 0

        ypin = pin('Y', 0, y, s['Y'])
        nxt = ypin if int_acc else y            # interrupt multiplexer
        equal = 0 if rst else (0 if not self.comp_en else neq(nxt, self.r))
        if equal is not None and self.comp_en and not rst:
            equal = 1 - equal
        inta = 0 if int_acc else 1
        afull = int(self.sp >= 28)
        own = dict(Y=y, D=dout, INTA=inta, AF=afull, EQ=equal)
        ext = dict(Y=ypin, D=dpin, INTA=pin('INTA', 2, inta, s['INTA_x']),
                   AF=pin('AF', 3, afull, s['AF_x']), EQ=pin('EQ', 4, equal, s['EQ_x']))
        err = 0
        for k in own:
            if en[k]:
                d = neq(own[k], ext[k])
                if d is None:
                    err = None
                    break
                err |= d
        out = dict(Y=y, Y_oe=int(oe['Y']), D=dout, D_oe=int(oe['D']), INTA=inta,
                   INTA_oe=int(oe['INTA']), AF=afull, AF_oe=int(oe['AF']), EQ=equal,
                   EQ_oe=int(oe['EQ']), ERR=err)
        plan = dict(hold=hold, rst=rst, int_acc=int_acc, y=y, nxt=nxt, push=push, pop=pop,
                    cnt=cnt, comp=comp, reset_sp=reset_sp, tos_new=tos_new)
        return out, plan

    def clock(self, p):
        if p['hold']:
            return
        if p['rst']:
            self.ar = self.irar = 0
            self.sp = 0
            self.items = []
            self.comp_en = 0
            self.pending = 0
            return
        if self.pending:
            self._push(self.irar)
        if p['pop'] is None:            # pop depends on an undefined counter
            self.items = [None] * len(self.items)
        elif p['pop']:
            self.sp = (self.sp - 1) & 63
            if self.items:
                self.items.pop()
        if p['push'] is not NOPUSH:
            self._push(p['push'])
        if p['tos_new'] is not NOPUSH and self.items:
            self.items[-1] = p['tos_new']
        if p['reset_sp']:
            self.sp = 0
            self.items = []
        self.cnt = p['cnt']
        if p['comp'] is not None:
            self.r, self.comp_en = p['comp']
        self.ar = p['nxt']
        self.irar = p['y']
        self.pending = int(bool(p['int_acc']))

    def _push(self, v):
        self.sp = (self.sp + 1) & 63
        self.items.append(v)
        if len(self.items) > STACK_DEPTH:
            self.items.pop(0)


FIELDS = 'I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED SLAVE FORCE INTA_x AF_x EQ_x'.split()
CFIELDS = 'I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED FAULT'.split()
OUTS = 'Y Y_oe D D_oe INTA INTA_oe AF AF_oe EQ EQ_oe ERR'.split()


def fmt(v, w=1):
    return 'x' * w if v is None else '%0*x' % (w, v)


def uses_tos(inst):
    return (inst < 0x30 and (inst & 15) >= 12) or inst in (0x34, 0x38, 0x3A)


def uses_stack(inst):
    if inst >= 0x30:
        return inst not in NO_STACK
    return (inst & 15) >= 12 or (inst & 3) in (1, 2)


def pick(rng, chip, phase, pending, line):
    """One random stimulus line that keeps the chip's state defined."""
    s = dict(S=rng.randrange(16), T=rng.getrandbits(12), M=rng.getrandbits(16),
             D=rng.getrandbits(16), A=rng.getrandbits(16), Y=rng.getrandbits(16),
             CIN_n=int(rng.random() < 0.08), FC=int(rng.random() < 0.05),
             RST_n=int(rng.random() > 0.003), INTR=int(rng.random() < 0.08),
             INTEN=int(rng.random() < 0.7), HOLD=int(rng.random() < 0.04),
             OED=int(rng.random() < 0.5), INTA_x=rng.getrandbits(1),
             AF_x=rng.getrandbits(1), EQ_x=rng.getrandbits(1))
    if rng.random() < 0.3:              # D-bus values the counter or R can match
        s['D'] = rng.choice([0, 1, 2, 3, chip.ar & 0xFFF0, chip.r, (chip.r - 1) & MASK])
    if rng.random() < 0.2:
        s['A'] = rng.choice([0, 1, 2, chip.r])
    while True:
        if phase == 'push':
            pool = [0x01, 0x11, 0x21, 0x05, 0x25, 0x09, 0x29, 0x31, 0x33, 0x35, 0x37, 0x39, 0x3B,
                    0x0D, 0x2D, 0x3A]
            inst = rng.choice(pool) if rng.random() < 0.6 else rng.randrange(64)
        elif phase == 'pop':
            pool = [0x02, 0x22, 0x06, 0x0A, 0x2A, 0x0C, 0x1E, 0x2E, 0x2F, 0x34, 0x38]
            inst = rng.choice(pool) if rng.random() < 0.6 else rng.randrange(64)
        else:
            inst = rng.randrange(64)
        if pending and (uses_stack(inst) and not s['FC']):
            continue
        if uses_tos(inst) and not chip.items and not s['FC']:
            continue
        break
    s['I'] = inst
    if pending:                         # the return-address push needs a normal cycle
        s['HOLD'] = 0
        s['RST_n'] = 1
    return s


def gen(cycles, seed):
    rng = random.Random(seed)
    chip = Seq()
    phase = 'mix'
    for line in range(cycles):
        if line % 200 == 0:
            phase = rng.choice(['push', 'pop', 'mix', 'mix'])
        slave = int(rng.random() < 0.25) if line % 500 < 100 else 0
        chip.slave = bool(slave)
        s = pick(rng, chip, phase, chip.pending, line)
        if len(chip.items) == STACK_DEPTH and not chip.pending and rng.random() < 0.2:
            # Call Coroutine on a full stack, then pop down to the bottom item
            s.update(I=0x2D, FC=0, RST_n=1, HOLD=0)
            phase = 'pop'
        s['SLAVE'] = slave
        s['FORCE'] = rng.getrandbits(5) if rng.random() < 0.05 else 0
        out, plan = chip.outputs(s)
        if slave and rng.random() < 0.9:
            # a master would put the same values on the pins
            s['Y'] = out['Y'] if out['Y'] is not None and not plan['int_acc'] else s['Y']
            if out['D'] is not None and s['OED']:
                s['D'] = out['D']
            s['INTA_x'], s['AF_x'] = out['INTA'], out['AF']
            if out['EQ'] is not None:
                s['EQ_x'] = out['EQ']
            out, plan = chip.outputs(s)
        chip.clock(plan)
        print(' '.join('%x' % s[k] for k in FIELDS))


def read_lines(path):
    with open(path) as f:
        return [l.split() for l in f if l.strip() and not l.startswith('#')]


def check(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    chip = Seq()
    bad = 0
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        s = {k: int(v, 16) for k, v in zip(FIELDS, sl)}
        chip.slave = bool(s['SLAVE'])
        out, plan = chip.outputs(s)
        chip.clock(plan)
        want = [out[k] for k in OUTS] + [chip.ar, chip.cnt, chip.sp, chip.tos()]
        got = [None if 'x' in v else int(v, 16) for v in tl]
        names = OUTS + ['AR', 'C', 'SP', 'TOS']
        diff = [(nm, w, g) for nm, w, g in zip(names, want, got) if w is not None and w != g]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29331 line %d: %s' % (n, ', '.join('%s want %x got %s' % (a, b, 'x' if c is None else '%x' % c) for a, b, c in diff)))
    if len(S) != len(T):
        print('am29331: %d stimulus lines, %d trace lines' % (len(S), len(T)))
        bad += 1
    print('am29331: %d cycles, %d mismatches' % (len(T), bad))
    return 1 if bad else 0


def cgen(cycles, seed):
    rng = random.Random(seed)
    master = Seq()
    phase = 'mix'
    resync = -1
    for line in range(cycles):
        if line % 200 == 0:
            phase = rng.choice(['push', 'pop', 'mix', 'mix'])
        s = pick(rng, master, phase, master.pending, line)
        s.update(SLAVE=0, FORCE=0)
        s['FAULT'] = 0
        if resync < 0 and rng.random() < 0.03 and not master.pending:
            # flip the test the instruction selects (or one feeding it)
            s['FAULT'] = 1 << (s['S'] if s['S'] < 12 else rng.randrange(8, 12))
            resync = rng.randrange(1, 6)
        elif resync == 0 and not master.pending:
            s['RST_n'], s['HOLD'] = 0, 0
            resync = -1
        elif resync > 0:
            resync -= 1
        out, plan = master.outputs(s)
        master.clock(plan)
        print(' '.join('%x' % s[k] for k in CFIELDS))


def pair_step(master, slave, s):
    ms = dict(s, SLAVE=0, FORCE=0, INTA_x=0, AF_x=0, EQ_x=0)
    mout, mplan = master.outputs(ms)
    # The bus: master drivers, else the external values.
    bus_y = mout['Y'] if mout['Y_oe'] else s['Y']
    bus_d = mout['D'] if mout['D_oe'] else s['D']
    ss = dict(s, T=s['T'] ^ s['FAULT'], SLAVE=1, FORCE=0, Y=bus_y, D=bus_d,
              INTA_x=mout['INTA'] if mout['INTA_oe'] else 1,
              AF_x=mout['AF'] if mout['AF_oe'] else 0,
              EQ_x=mout['EQ'] if mout['EQ_oe'] else 0)
    if bus_y is None or bus_d is None or ss['EQ_x'] is None:
        sout, splan = {'ERR': None}, None
    else:
        sout, splan = slave.outputs(ss)
    master.clock(mplan)
    if splan is None:
        slave.ar = None
    else:
        slave.clock(splan)
    return mout, sout


def ccheck(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    master, slave = Seq(), Seq(slave=True)
    bad = errs = unknown = 0
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        s = {k: int(v, 16) for k, v in zip(CFIELDS, sl)}
        mout, sout = pair_step(master, slave, s)
        want = [mout[k] for k in OUTS] + [sout['ERR']]
        got = [None if 'x' in v else int(v, 16) for v in tl]
        errs += 1 if sout['ERR'] else 0
        unknown += sout['ERR'] is None
        diff = [(i, w, g) for i, (w, g) in enumerate(zip(want, got)) if w is not None and w != g]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29331 pair line %d: %s' % (n, ', '.join('%s want %x got %s' % (
                    (OUTS + ['SLAVE_ERR'])[i], w, 'x' if g is None else '%x' % g) for i, w, g in diff)))
    print('am29331 master/slave: %d cycles, %d mismatches (%d slave errors, %d unchecked)'
          % (len(T), bad, errs, unknown))
    return 1 if bad else 0


def run_program(chip, rom, cycles, extra=None):
    """Run the chip against a microprogram memory rom{addr: (I, D, A, S)}."""
    visits = {}
    for c in range(cycles):
        inst, d, a, sel = rom.get(chip.ar, (0x30, 0, 0, 0))
        s = dict(I=inst, S=sel, T=0, M=0, D=d, A=a, Y=0, CIN_n=0, FC=0, RST_n=1, INTR=0,
                 INTEN=0, HOLD=0, OED=0, SLAVE=0, FORCE=0, INTA_x=0, AF_x=0, EQ_x=0)
        if extra:
            s.update(extra(c, chip) or {})
        visits[chip.ar] = visits.get(chip.ar, 0) + 1
        out, plan = chip.outputs(s)
        chip.clock(plan)
    return visits


def selftest():
    errors = 0

    def expect(what, got, want):
        nonlocal errors
        if got != want:
            errors += 1
            print('selftest %s: got %r want %r' % (what, got, want))

    # Figure 3-2: FOR D n ... END FOR runs the body n times; 0 means 65,536.
    for n, want in ((10, 10), (1, 1), (0, 65536)):
        chip = Seq()
        rom = {0: (0x31, n, 0, 0), 1: (0x30, 0, 0, 0), 2: (0x2F, 0, 0, 0), 3: (0x20, 3, 0, 0)}
        v = run_program(chip, rom, 3 * want + 5)
        expect('FOR D %d body' % n, v.get(1), want)
        expect('FOR D %d stack' % n, chip.sp, 0)
    # Call / return.
    chip = Seq()
    rom = {0: (0x21, 0x100, 0, 0), 0x100: (0x30, 0, 0, 0), 0x101: (0x2E, 0, 0, 0)}
    run_program(chip, rom, 3)
    expect('return address', chip.ar, 1)
    # Multiway: D15-D4 : M set selected by D1-D0.
    chip = Seq()
    s = dict(I=0x28, S=0, T=0, M=0x4321, D=0xABC2, A=0, Y=0, CIN_n=0, FC=0, RST_n=1, INTR=0,
             INTEN=0, HOLD=0, OED=0, SLAVE=0, FORCE=0, INTA_x=0, AF_x=0, EQ_x=0)
    expect('multiway', chip.outputs(s)[0]['Y'], 0xABC3)
    # Interrupt: the return address is pushed in the next cycle, RETURN resumes.
    chip = Seq()
    rom = {0: (0x30, 0, 0, 0), 1: (0x30, 0, 0, 0), 2: (0x30, 0, 0, 0),
           0x200: (0x30, 0, 0, 0), 0x201: (0x2E, 0, 0, 0)}
    v = run_program(chip, rom, 5, lambda c, ch: dict(INTR=1, INTEN=1, Y=0x200) if c == 1 else None)
    expect('interrupt resume', chip.ar, 3)
    expect('interrupt stack', chip.sp, 0)
    # Stack: 33 deep, overflow overwrites the bottom, A-FULL from 28.
    chip = Seq()
    for i in range(35):
        out, plan = chip.outputs(dict(s, I=0x35, D=i))
        expect('A-FULL at SP %d' % chip.sp, out['AF'], int(chip.sp >= 28))
        chip.clock(plan)
    expect('overflow keeps 33', chip.items[0], 2)
    # Test conditions C-F.
    expect('C+Z', test_mux(12, 1 << 11), 1)
    expect('/C+Z', test_mux(13, 1 << 8), 0)
    expect('N^V', test_mux(14, 1 << 9), 1)
    expect('(N^V)+Z', test_mux(15, (1 << 9) | (1 << 10)), 0)
    print('selftest: %d errors' % errors)
    return 1 if errors else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'cgen':
        cgen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3])
    if cmd == 'ccheck':
        return ccheck(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
