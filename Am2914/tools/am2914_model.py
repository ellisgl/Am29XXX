#!/usr/bin/env python3
"""Reference model of the Am2914 vectored priority interrupt controller.

Written from the 1985 datasheet's instruction list and the 1983 "Detailed
Logic Description" (docs/Am2914_1983-databook-and-appnotes.pdf): the control
function tables of Figure 11 and the text describing Figures 1-9, separately
from the RTL. Instructions are handled by name, not through the A..S control
lines of Table 1.

The selftest wires three chips as the ripple cascade of the application note
and checks, against an abstract interrupt system, that reading vectors always
gives the highest pending unmasked request at or above the status pointer,
and that the pointer moves as the datasheet says.

Usage:
    am2914_model.py selftest
    am2914_model.py gen <cycles> <seed>
    am2914_model.py check <stim> <trace>
"""
import random
import sys

FIELDS = 'P_n LB I IE_n M_in S_in ID_n GAR_n GE_n'.split()
OUTS = 'M_out M_oe S_out S_oe V V_oe IR_n PD RD_n GAS_n GS_n SO_n'.split()
STATE = 'INR MK ST X VCE GSF IRE SOF'.split()
TRACE = OUTS + STATE
GATED = {'M_out': 'M_oe', 'S_out': 'S_oe', 'V': 'V_oe'}

(MCLR, CLRIN, CLRMB, CLRMR, CLRVC, RDVC, RDSTA, RDM, SETM, LDSTA, BCLRM, BSETM, CLRM, DISIN,
 LDM, ENIN) = range(16)


class Am2914:
    def __init__(self):
        self.lat = 0        # interrupt latches (pulse catchers)
        self.inr = 0        # interrupt register
        self.mk = 0         # mask register (1 = masked)
        self.st = 0         # status register
        self.x = 0          # vector hold register
        self.vce = 0        # vector clear enable flip-flop
        self.gs_n = 0       # lowest group enabled flip-flop (the GS pin, LOW = lowest)
        self.ire = 0        # interrupt request enable flip-flop
        self.so_n = 0       # status overflow flip-flop (the SO pin, LOW = overflow)

    def op(self, s):
        return None if s['IE_n'] else s['I']

    def comb(self, s):
        """Everything combinational from the state and the pins."""
        op = self.op(s)
        c = {}
        r = self.inr & ~self.mk & 0xFF
        c['det'] = int(r != 0)
        c['v'] = r.bit_length() - 1 if r else 0
        a = int(c['det'] and c['v'] >= self.st)
        c['pass_all'] = a & s['ID_n']
        c['M_oe'] = int(op in (RDM, CLRMR))
        c['mb'] = self.mk if c['M_oe'] else s['M_in']
        c['S_oe'] = int(op == RDSTA and self.gs_n == 0)
        c['V_oe'] = int(op == RDVC and c['pass_all'] == 1)
        c['GAS_n'] = int(not (c['V_oe'] and c['v'] == 7))
        c['IR_n'] = int(not (c['pass_all'] and self.ire))
        c['RD_n'] = int(s['ID_n'] and self.gs_n and not a)
        c['PD'] = int(not self.gs_n or a)
        # interrupt clears
        if op in (MCLR, CLRIN):
            c['clr'] = 0xFF
        elif op in (CLRMB, CLRMR):
            c['clr'] = c['mb']
        elif op == CLRVC and self.vce:
            c['clr'] = 1 << self.x
        else:
            c['clr'] = 0
        return c

    def latches(self, s, clr):
        """Level-sensitive latches for the present pins and clears."""
        want = ~s['P_n'] & 0xFF                     # LOW on P = request
        if s['LB']:
            self.lat = want                         # transparent
        else:
            self.lat = want | (self.lat & ~clr)     # set wins over clear

    def outputs(self, s):
        c = self.comb(s)
        self.latches(s, c['clr'])
        return {'M_out': self.mk if c['M_oe'] else None, 'M_oe': c['M_oe'],
                'S_out': self.st if c['S_oe'] else None, 'S_oe': c['S_oe'],
                'V': c['v'] if c['V_oe'] else None, 'V_oe': c['V_oe'],
                'IR_n': c['IR_n'], 'PD': c['PD'], 'RD_n': c['RD_n'], 'GAS_n': c['GAS_n'],
                'GS_n': self.gs_n, 'SO_n': self.so_n}

    def clock(self, s):
        op = self.op(s)
        c = self.comb(s)
        self.latches(s, c['clr'])
        n = {}
        n['inr'] = self.lat & ~c['clr'] & 0xFF
        mk = self.mk
        if op == SETM:
            mk = 0xFF
        elif op in (MCLR, CLRM):
            mk = 0
        elif op == BCLRM:
            mk &= ~c['mb'] & 0xFF
        elif op == BSETM:
            mk |= c['mb']
        elif op == LDM:
            mk = c['mb']
        n['mk'] = mk
        st = self.st
        if op == MCLR:
            st = 0
        elif op == RDVC:
            st = (c['v'] + 1) & 7 if c['pass_all'] else 0
        elif op == LDSTA:
            st = 0 if s['GE_n'] else (self.st if c['S_oe'] else s['S_in'])
        n['st'] = st
        gs = self.gs_n
        if op == MCLR:
            gs = s['GAR_n']
        elif op == LDSTA:
            gs = s['GE_n']
        elif op == RDVC:
            gs = int((s['GAR_n'] and not c['det']) or not c['GAS_n'] or not s['ID_n'])
        n['gs_n'] = gs
        n['x'] = c['v'] if op == RDVC else self.x
        n['vce'] = c['pass_all'] if op == RDVC else 0 if op in (MCLR, CLRIN, CLRVC) else self.vce
        n['ire'] = 1 if op in (MCLR, ENIN) else 0 if op == DISIN else self.ire
        n['so_n'] = c['GAS_n'] if op in (MCLR, RDVC, LDSTA) else self.so_n
        for k, v in n.items():
            setattr(self, k, v)

    def state(self):
        return [self.inr, self.mk, self.st, self.x, self.vce, self.gs_n, self.ire, self.so_n]

    def step(self, s):
        o = self.outputs(s)
        self.clock(s)
        return [o[k] for k in OUTS] + self.state()


# ------------------------------------------------------------------ cascade
def cascade_pins(chips, common, p_n):
    """Pins of a ripple cascade, chip 0 the lowest priority: RD of chip k+1
    drives ID of chip k, GAS of chip k drives GAR of chip k+1, and chip 0's
    GAR and the top chip's ID are tied (LOW and HIGH)."""
    k = len(chips)
    pins = [dict(common, P_n=p_n[i], ID_n=1, GAR_n=1) for i in range(k)]
    for i in range(k - 1, -1, -1):                  # ID ripples down from the top
        if i < k - 1:
            pins[i]['ID_n'] = chips[i + 1].comb(pins[i + 1])['RD_n']
    pins[0]['GAR_n'] = 0
    for i in range(1, k):                           # GAS ripples up
        pins[i]['GAR_n'] = chips[i - 1].comb(pins[i - 1])['GAS_n']
    return pins


def cascade_step(chips, common, p_n):
    pins = cascade_pins(chips, common, p_n)
    outs = [c.outputs(p) for c, p in zip(chips, pins)]
    for c, p in zip(chips, pins):
        c.clock(p)
    return outs


def selftest():
    rng = random.Random(5)
    bad = 0
    n_chips = 3
    for trial in range(300):
        chips = [Am2914() for _ in range(n_chips)]
        common = dict(LB=0, IE_n=0, M_in=0, S_in=0, GE_n=1)
        idle = [0xFF] * n_chips
        cascade_step(chips, dict(common, I=MCLR), idle)
        pending = set()                             # (group, level)
        ptr = (0, 0)                                # lowest accepted (group, level)
        for _ in range(60):
            r = rng.random()
            if r < 0.5:                             # pulse some requests
                p_n = [0xFF] * n_chips
                for _ in range(rng.randrange(1, 3)):
                    g, l = rng.randrange(n_chips), rng.randrange(8)
                    p_n[g] &= ~(1 << l)
                    pending.add((g, l))
                cascade_step(chips, dict(common, I=ENIN), p_n)
                cascade_step(chips, dict(common, I=ENIN), idle)   # into the register
                continue
            # on INTERRUPT REQUEST (wired-OR of IR), read a vector
            want = max(pending) if pending else None
            if want is not None and want < ptr:
                want = None
            pins = cascade_pins(chips, dict(common, I=RDVC), idle)
            ir = [c.comb(p)['IR_n'] for c, p in zip(chips, pins)]
            if min(ir) == 1 and want is None:       # no request: microcode does not read
                continue
            outs = cascade_step(chips, dict(common, I=RDVC), idle)
            got = [(g, o['V']) for g, o in enumerate(outs) if o['V_oe']]
            exp = [want] if want else []
            if got != exp or (min(ir) == 0) != bool(want):
                bad += 1
                if bad < 10:
                    print('trial %d: pending %s ptr %s: read %s IR %s, want %s'
                          % (trial, sorted(pending), ptr, got, ir, exp))
                break
            if want:
                g, l = want
                ptr = (g, l + 1) if l < 7 else (g + 1, 0)
                cascade_step(chips, dict(common, I=CLRVC), idle)
                pending.discard(want)
                # the pointer as the chips hold it: only the lowest group's GS is LOW
                lows = [g for g, c in enumerate(chips) if c.gs_n == 0]
                if ptr[0] < n_chips and (lows != [ptr[0]] or chips[ptr[0]].st != ptr[1]):
                    bad += 1
                    if bad < 10:
                        print('trial %d: pointer %s but GS LOW %s status %s'
                              % (trial, ptr, lows, [c.st for c in chips]))
                    break
                if l == 7 and chips[g].so_n != 0:
                    bad += 1
                    print('trial %d: no status overflow after vector 7' % trial)
                    break
            if ptr[0] >= n_chips:                   # past the top: start again
                break
    print('selftest: %d errors' % bad)
    return 1 if bad else 0


def gen(cycles, seed):
    rng = random.Random(seed)
    weights = [1, 2, 2, 2, 3, 6, 2, 2, 1, 2, 2, 2, 1, 1, 2, 2]
    for n in range(cycles):
        i = 0 if n == 0 else rng.choices(range(16), weights)[0]
        p = 0xFF
        if rng.random() < 0.4:
            p &= ~rng.getrandbits(8) | rng.getrandbits(8)
        s = dict(P_n=p, LB=int(rng.random() < 0.3), I=i, IE_n=int(rng.random() < 0.1),
                 M_in=rng.getrandbits(8), S_in=rng.getrandbits(3), ID_n=int(rng.random() < 0.85),
                 GAR_n=int(rng.random() < 0.8), GE_n=rng.randrange(2))
        print(' '.join('%x' % s[f] for f in FIELDS))


def read(path):
    return [[int(x, 16) if 'x' not in x and 'z' not in x else -1 for x in l.split()]
            for l in open(path) if l.strip()]


def check(stim_path, trace_path):
    stim = [dict(zip(FIELDS, v)) for v in read(stim_path)]
    trace = [dict(zip(TRACE, v)) for v in read(trace_path)]
    if len(stim) != len(trace):
        print('am2914: %d stimulus lines but %d trace lines' % (len(stim), len(trace)))
        return 1
    chip = Am2914()
    bad = 0
    for n, (s, t) in enumerate(zip(stim, trace)):
        want = dict(zip(TRACE, chip.step(s)))
        diff = [k for k in TRACE if want[k] is not None and want[k] != t[k]]
        if diff:
            bad += 1
            if bad <= 10:
                print('am2914 line %d: %s' % (n, ', '.join('%s want %x got %x' % (k, want[k], t[k])
                                                           for k in diff)))
    print('am2914: %d cycles, %d mismatches' % (len(stim), bad))
    return 1 if bad else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'selftest':
        return selftest()
    if cmd == 'gen':
        gen(int(argv[2]), int(argv[3]))
        return 0
    if cmd == 'check':
        return check(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
