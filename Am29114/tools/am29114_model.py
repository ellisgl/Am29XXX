#!/usr/bin/env python3
"""Reference model of the Am29114 real-time interrupt controller.

Written from the 1986 advance information (docs/Am29114_datasheet.pdf): the
pin descriptions, the functional description and Table 1 with its notes,
separately from the RTL. The sheet has no logic diagrams, so the readings
listed in docs/datasheet-notes.md fill the gaps.

The selftest has two parts:
- directed checks of each instruction and of the Table 1 notes;
- two chips cascaded as in Figure 2 (CASOUT1/2 to the next chip's
  CASIN1/2, MINTR wire-ORed, MINTA shared), driven with random pulses, masks,
  acknowledges and CHSRs. It checks MINTR and every acknowledged vector
  against an abstract 16-level interrupt system.

Usage:
    am29114_model.py selftest
    am29114_model.py gen <cycles> <seed>
    am29114_model.py check <stim> <trace>
"""
import random
import sys

# One stimulus line per clock cycle. INTA_n is applied first, then INTB_n:
# a request LOW in INTA_n only is a pulse shorter than the cycle.
FIELDS = 'INTA_n INTB_n IM I IEN_n CS_n MINTA_n CASIN1 CASIN2 RESET PD D_in'.split()
OUTS = 'D_out D_oe V V_oe VEN_n MINTR_n CASOUT1 CASOUT2'.split()
STATE = 'IR MK IS OUT DLY CI1D'.split()
TRACE = OUTS + STATE
GATED = {'D_out': 'D_oe', 'V': 'V_oe'}

(MCLR, CHSR, CCIR, NOOP, BSMK, BCMK, LDMK, RDMK, BSSR, BCSR, LDSR, RDSR, BSIR, BCIR, LDIR,
 RDIR) = range(16)


def top(x):
    """Highest set bit of x, or 0."""
    return x.bit_length() - 1 if x else 0


class Am29114:
    def __init__(self, clocked=False):
        self.clocked = clocked  # Am29114_CLK: requests sampled at the clock edge only
        self.lat = 0            # interrupt latches (pulse mode)
        self.ir = 0             # interrupt register
        self.mk = 0             # mask register (1 = disabled)
        self.is_ = 0            # in-service register
        self.out = 0            # vector output register
        self.ven_n = 1          # vector-enable flip-flop (the VEN pin)
        self.dly = 0            # delay register: {any, S} of the in-service encoder
        self.ci1d = 0           # CASIN1, delayed (post-delay mode)

    def latches(self, s, intr_n):
        """The S-R latches: set by INT LOW, reset by their interrupt register
        bit (or RESET). Transparent in level mode (IM HIGH)."""
        want = ~intr_n & 0xFF
        if s['IM']:
            self.lat = want
        else:
            clr = 0xFF if s['RESET'] else self.ir
            self.lat = want | (self.lat & ~clr)

    def op(self, s):
        if s['IEN_n']:
            return NOOP
        if s['I'] >= BSMK and s['CS_n']:
            return NOOP
        return s['I']

    def comb(self, s):
        op = self.op(s)
        c = {}
        act = self.ir & ~self.mk & 0xFF
        c['det'] = int(act != 0)
        c['v'] = top(act)
        c['any_now'], c['s_now'] = int(self.is_ != 0), top(self.is_)
        if s['PD']:
            c['any'], c['s'], c['ci1'] = self.dly >> 3, self.dly & 7, self.ci1d
        else:
            c['any'], c['s'], c['ci1'] = c['any_now'], c['s_now'], s['CASIN1']
        c['pass'] = int(c['det'] and (not c['any'] or c['v'] > c['s']))
        c['MINTR_n'] = int(not (c['pass'] and s['MINTA_n'] and not c['ci1'] and not s['CASIN2']))
        c['CASOUT1'] = c['any_now'] | s['CASIN1']
        c['CASOUT2'] = c['det'] | s['CASIN2']
        c['V'] = self.out
        c['V_oe'] = int(not s['MINTA_n'] and not self.ven_n)
        c['VEN_n'] = self.ven_n
        c['D_oe'] = int(op in (RDMK, RDSR, RDIR) and not s['RESET'])  # 1987 Rev C timing
        c['D_out'] = {RDMK: self.mk, RDSR: self.is_, RDIR: self.ir}.get(op, 0)
        c['op'] = op
        return c

    def outputs(self, s):
        c = self.comb(s)
        o = {k: c[k] for k in OUTS}
        for k, oe in GATED.items():
            if not o[oe]:
                o[k] = None
        return o

    def clock(self, s):
        c = self.comb(s)
        op, d = c['op'], s['D_in']
        ack = not s['MINTA_n'] and not self.ven_n
        hs = 1 << c['s'] if c['any'] and not c['ci1'] else 0  # CHSR / CCIR target
        ir = self.lat | (0 if s['IM'] else self.ir)
        if op == CCIR:
            ir &= ~hs
        elif op == BSIR:
            ir |= d
        elif op == BCIR:
            ir &= ~d
        elif op == LDIR:
            ir = d
        if ack:                             # note 6: the acknowledge wins
            ir &= ~(1 << self.out)
        is_ = self.is_
        if op == CHSR:
            is_ &= ~hs
        if ack:
            is_ |= 1 << self.out
        if op == BSSR:                      # note 5: the instruction wins
            is_ |= d
        elif op == BCSR:
            is_ &= ~d
        elif op == LDSR:
            is_ = d
        mk = self.mk
        if op == BSMK:
            mk |= d
        elif op == BCMK:
            mk &= ~d
        elif op == LDMK:
            mk = d
        if s['RESET'] or op == MCLR:
            ir = is_ = mk = 0
        self.ir, self.is_, self.mk = ir & 0xFF, is_ & 0xFF, mk & 0xFF
        self.out = c['v']
        self.ven_n = int(not (c['det'] and not s['CASIN2']))
        self.dly = c['any_now'] << 3 | c['s_now']
        self.ci1d = s['CASIN1']

    def state(self):
        return [self.ir, self.mk, self.is_, self.out, self.dly, self.ci1d]

    def step(self, s):
        """One stimulus line: requests, outputs, clock edge. Returns the trace."""
        if not self.clocked:
            self.latches(s, s['INTA_n'])
        self.latches(s, s['INTB_n'])
        o = self.outputs(s)
        self.clock(s)
        self.latches(s, s['INTB_n'])     # the new interrupt register clears latches
        return [o[k] for k in OUTS] + self.state()


def pins(**kw):
    s = dict(INTA_n=0xFF, INTB_n=0xFF, IM=0, I=NOOP, IEN_n=1, CS_n=1, MINTA_n=1, CASIN1=0,
             CASIN2=0, RESET=0, PD=0, D_in=0)
    s.update(kw)
    return s


def directed():
    """Checks of single instructions and the Table 1 notes. Returns errors."""
    bad = 0

    def expect(what, got, want):
        nonlocal bad
        if got != want:
            bad += 1
            print('directed: %s: got %s, want %s' % (what, got, want))

    c = Am29114()
    c.step(pins(RESET=1))
    expect('RESET turns D off', (c.outputs(pins(I=RDIR, IEN_n=0, CS_n=0, RESET=1))['D_oe'],
                                 c.outputs(pins(I=RDIR, IEN_n=0, CS_n=0))['D_oe']), (0, 1))
    c.step(pins(INTA_n=0xFF & ~0x24))            # pulse on INT2, INT5
    expect('pulse caught', c.ir, 0x24)
    o = c.outputs(pins())
    expect('MINTR on request', o['MINTR_n'], 0)
    expect('vector register', c.out, 0)          # loaded with the pre-edge vector
    c.step(pins())
    expect('vector register', c.out, 5)
    expect('VEN set', c.ven_n, 0)
    o = c.outputs(pins(MINTA_n=0))
    expect('V on acknowledge', (o['V'], o['MINTR_n']), (5, 1))
    c.step(pins(MINTA_n=0))
    expect('ack clears IR, sets IS', (c.ir, c.is_), (0x04, 0x20))
    o = c.outputs(pins())
    expect('INT2 below in-service', o['MINTR_n'], 1)
    expect('CASOUT1, CASOUT2', (o['CASOUT1'], o['CASOUT2']), (1, 1))
    c.step(pins(INTB_n=0x7F))                    # INT7 above in-service 5
    o = c.outputs(pins())
    expect('INT7 above in-service', o['MINTR_n'], 0)
    c.step(pins(I=CHSR, IEN_n=0, CASIN1=1))
    expect('CASIN1 blocks CHSR', c.is_, 0x20)
    c.step(pins(I=CHSR, IEN_n=0))
    expect('CHSR', c.is_, 0)
    c.step(pins(I=LDMK, IEN_n=0, CS_n=1, D_in=0xFF))
    expect('CS HIGH ignores LDMK', c.mk, 0)
    c.step(pins(I=LDMK, IEN_n=0, CS_n=0, D_in=0x84))
    expect('LDMK', c.mk, 0x84)
    o = c.outputs(pins())
    expect('all masked', (o['MINTR_n'], o['CASOUT2']), (1, 0))
    o = c.outputs(pins(I=RDIR, IEN_n=0, CS_n=0))
    expect('RDIR', (o['D_out'], o['D_oe']), (0x84, 1))
    c.step(pins(I=BCMK, IEN_n=0, CS_n=0, D_in=0x04))
    expect('BCMK', c.mk, 0x80)
    c.step(pins(I=BSSR, IEN_n=0, CS_n=0, D_in=0x10))
    expect('BSSR', c.is_, 0x10)
    c.step(pins(I=CCIR, IEN_n=0))                # IS top 4: IR bit 4 not set
    expect('CCIR (no match)', c.ir, 0x84)
    c.step(pins(I=BSIR, IEN_n=0, CS_n=0, D_in=0x10))
    c.step(pins(I=CCIR, IEN_n=0))
    expect('CCIR', c.ir, 0x84)
    # note 6: an acknowledge beats BSIR on the same bit; note 5: BCSR beats it
    c.step(pins(I=LDMK, IEN_n=0, CS_n=0, D_in=0))
    c.step(pins(I=LDSR, IEN_n=0, CS_n=0, D_in=0))
    c.step(pins())
    expect('vector 7 ready', (c.out, c.ven_n), (7, 0))
    c.step(pins(MINTA_n=0, I=BSIR, IEN_n=0, CS_n=0, D_in=0x80))
    expect('note 6', c.ir & 0x80, 0)
    c.ir |= 0x80
    c.step(pins())
    c.step(pins(MINTA_n=0, I=BCSR, IEN_n=0, CS_n=0, D_in=0x80))
    expect('note 5', c.is_ & 0x80, 0)
    # level mode: the interrupt register follows the lines
    c.step(pins(RESET=1))
    c.step(pins(IM=1, INTA_n=0xFE, INTB_n=0xFE))
    expect('level held', c.ir, 0x01)
    c.step(pins(IM=1, INTA_n=0xFE, INTB_n=0xFF))
    expect('level released', c.ir, 0)
    # post-delay: CHSR clears the bit that was highest one cycle earlier
    c.step(pins(I=LDSR, IEN_n=0, CS_n=0, D_in=0x0A))
    c.step(pins(I=BSSR, IEN_n=0, CS_n=0, D_in=0x40, PD=1))
    c.step(pins(I=CHSR, IEN_n=0, PD=1))
    expect('post-delay CHSR', c.is_, 0x42)
    return bad


def cascade(cycles=20000, seed=5):
    """Two chips as in Figure 2, against an abstract 16-level system."""
    rng = random.Random(seed)
    hi, lo = Am29114(), Am29114()
    bad = acks = 0
    pend = 0            # requests in the interrupt registers: bit 8 + k is hi's INTk
    serv = 0            # in service
    mask = 0
    ack_next = False
    seen = 0            # the active requests in the MINTR cycle: the vector register's source
    for n in range(cycles):
        new_mask = mask
        pulse = 0 if ack_next or n == 0 or rng.random() < 0.6 else 1 << rng.randrange(16)
        i, cs_hi, cs_lo, d_hi, d_lo, ien = NOOP, 1, 1, 0, 0, 1
        if not ack_next and n:
            r = rng.random()
            if serv and r < 0.12:
                i, ien = CHSR, 0
            elif r < 0.14:
                i, ien, cs_hi, cs_lo = LDMK, 0, 0, 0
                new_mask = rng.getrandbits(16) & rng.getrandbits(16)
                d_hi, d_lo = new_mask >> 8, new_mask & 0xFF
        base = dict(I=i, IEN_n=ien, MINTA_n=0 if ack_next else 1, RESET=int(n == 0))
        sh = pins(INTA_n=~(pulse >> 8) & 0xFF, CS_n=cs_hi, D_in=d_hi, **base)
        o_hi = hi.outputs(dict(sh, INTA_n=0xFF))
        sl = pins(INTA_n=~pulse & 0xFF, CS_n=cs_lo, D_in=d_lo, CASIN1=o_hi['CASOUT1'],
                  CASIN2=o_hi['CASOUT2'], **base)
        for chip, s in ((hi, sh), (lo, sl)):
            chip.latches(s, s['INTA_n'])
            chip.latches(s, s['INTB_n'])
        o_hi, o_lo = hi.outputs(sh), lo.outputs(sl)
        mintr = o_hi['MINTR_n'] & o_lo['MINTR_n']
        act = pend & ~mask & 0xFFFF
        if n and not ack_next:
            want = int(not (act and (not serv or top(act) > top(serv))))
            if mintr != want:
                bad += 1
                if bad <= 10:
                    print('cascade %d: MINTR %d, want %d (pend %04x mask %04x serv %04x)'
                          % (n, mintr, want, pend, mask, serv))
        if ack_next:
            vecs = [8 + o_hi['V'] if o_hi['V_oe'] else None, o_lo['V'] if o_lo['V_oe'] else None]
            got = [v for v in vecs if v is not None]
            if len(got) != 1 or got[0] != top(seen) or not pend >> got[0] & 1:
                bad += 1
                if bad <= 10:
                    print('cascade %d: acknowledged %s, want %d' % (n, vecs, top(seen)))
            else:
                acks += 1
                pend &= ~(1 << got[0])
                serv |= 1 << got[0]
        if i == CHSR:
            serv &= ~(1 << top(serv))
        hi.clock(sh)
        lo.clock(sl)
        for chip, s in ((hi, sh), (lo, sl)):
            chip.latches(s, s['INTB_n'])
        pend |= pulse
        mask = new_mask
        seen = act
        ack_next = not ack_next and mintr == 0 and n > 0
    print('cascade: %d cycles, %d acknowledged, %d errors' % (cycles, acks, bad))
    return bad


def selftest():
    bad = directed() + cascade()
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    im = pd = 0
    weights = [1, 4, 3, 2, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 1, 2]
    for n in range(cycles):
        if rng.random() < 0.01:
            im ^= 1
        if rng.random() < 0.01:
            pd ^= 1
        a = 0xFF
        if rng.random() < 0.4:
            a &= ~(1 << rng.randrange(8))
        if rng.random() < 0.1:
            a &= rng.getrandbits(8) | rng.getrandbits(8)
        b = a if rng.random() < 0.5 else 0xFF   # LOW in A only: a short pulse
        s = dict(INTA_n=a, INTB_n=b, IM=im, I=rng.choices(range(16), weights)[0],
                 IEN_n=int(rng.random() < 0.3), CS_n=int(rng.random() < 0.15),
                 MINTA_n=int(rng.random() < 0.6), CASIN1=int(rng.random() < 0.1),
                 CASIN2=int(rng.random() < 0.1), RESET=int(n == 0 or rng.random() < 0.01),
                 PD=pd, D_in=rng.getrandbits(8) & rng.getrandbits(8))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path, clocked=False, name='am29114'):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('%s: %d stimulus lines but %d trace lines' % (name, len(stim), len(trace)))
        return 1
    chip = Am29114(clocked)
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('%s line %d: %s' % (name, n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                             for k in diff)))
    print('%s: %d cycles, %d mismatches' % (name, len(stim), bad))
    return 1 if bad else 0


def main(argv, clocked=False, name='am29114'):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3], clocked, name)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
