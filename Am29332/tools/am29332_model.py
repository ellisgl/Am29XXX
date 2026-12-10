#!/usr/bin/env python3
"""Reference model for the Am29332 32-bit ALU, written from the AMD 1987
Am29332 Instruction Manual (per-instruction definitions, Appendix A BCD,
Appendix B multiply/divide) and the 1988 data book sheet (pp. 3-36..3-73:
pins, status register, master/slave, parity).

  selftest                      Appendix examples, field-op examples, and
                                whole multiply/divide/BCD programs checked
                                against Python arithmetic
  gen N SEED / check STIM TRACE one chip, pin by pin
  cgen N SEED / ccheck ...      a master/slave pair (faults on the slave's DA)

Stimulus (hex): I DA DB PA PB P W BOROW MCIN MLINK MM RS HOLD OEY_n SLAVE
                FORCE Y_x PY_x ST_x PERR_x
  I is I8..I0. ST_x is the status pins as other devices drive them
  {L,V,N,Z,C}; FORCE (bit 0 Y, 1 PY, 2 status pins, 3 PERR) puts the _x
  values on pins the chip drives (contention).
Trace (hex): Y Y_oe PY ST ST_oe PERR PERR_oe MSERR, then after the clock
             edge STATUS Q
"""
import random
import sys

M32 = 0xFFFFFFFF
# status register bit numbers
B_C, B_N, B_V, B_Z, B_L, B_M, B_S = 16, 17, 18, 19, 20, 21, 22
FLAG_BIT = dict(C=B_C, N=B_N, V=B_V, Z=B_Z, L=B_L, M=B_M, S=B_S)
RO_BITS = (1 << 13) | (1 << 14) | (1 << 15) | (1 << 23)
UNDEFINED_OPS = (0x1E, 0x1F, 0x4C, 0x4D)


def bit(x, i):
    return (x >> i) & 1


def sext(x, w, to):
    x &= (1 << w) - 1
    if bit(x, w - 1):
        x |= ((1 << to) - 1) & ~((1 << w) - 1)
    return x


def field_mask(p, w):
    """Bits p .. p+w-1, clipped at bit 31 (no wraparound); w = 0 is 32."""
    w = 32 if w == 0 else w
    return (((1 << w) - 1) << p) & M32


def status_read(st, borow):
    """The status register as read: bits 13-15 computed, bit 23 LOW."""
    c, z, n, v = bit(st, B_C), bit(st, B_Z), bit(st, B_N), bit(st, B_V)
    b13 = ((c if borow else 1 - c) | z)
    b14 = n ^ v
    b15 = b14 | z
    return (st & ~RO_BITS) | (b13 << 13) | (b14 << 14) | (b15 << 15)


def add_flags(a, b, cin, w):
    """w-bit a + b + cin: (sum, carry out, overflow)."""
    wm = (1 << w) - 1
    s = (a & wm) + (b & wm) + cin
    cmsb = ((a & (wm >> 1)) + (b & (wm >> 1)) + cin) >> (w - 1)
    cout = s >> w
    return s & wm, cout, cmsb ^ cout


def nibble_carries(a, b, cin):
    """Appendix A: decimal nibble carries for a 32-bit binary add."""
    nc = 0
    c = cin
    dprev = 0
    for i in range(8):
        ab = ((a >> 4 * i) & 15) + ((b >> 4 * i) & 15)
        t = ab + c
        d = int(t > 9 or (ab == 9 and dprev and not c))
        nc |= d << i
        dprev = d
        c = t >> 4
    return nc


def nibble_borrows(a, b_inv, cin):
    """Nibble borrows: the complement of each binary inter-nibble carry of
    a + b_inv + cin (b_inv is the already-complemented subtrahend)."""
    nb = 0
    c = cin
    for i in range(8):
        t = ((a >> 4 * i) & 15) + ((b_inv >> 4 * i) & 15) + c
        c = t >> 4
        nb |= (1 - c) << i
    return nb


def execute(st, q, s):
    """One instruction. Returns (Y, new status, new Q, set of flags whose
    ALU values the status pins may show)."""
    i = s['I']
    op = i & 0x7F
    bwc = (i >> 7) & 3
    nb = 4 if bwc == 0 else bwc
    w = 8 * nb
    wm = (1 << w) - 1
    bm = wm                                  # byte mask in the 32-bit word
    A, B = s['DA'], s['DB']
    borow = s['BOROW']
    cflag, lflag = bit(st, B_C), bit(st, B_L)
    cin_m = s['MCIN'] if s['MM'] else cflag  # macro / micro carry
    lin_m = s['MLINK'] if s['MM'] else lflag  # macro / micro link
    nflag, mflag, sflag, zflag = bit(st, B_N), bit(st, B_M), bit(st, B_S), bit(st, B_Z)
    # format 2 position and width
    p6 = (st & 63) if bit(i, 8) else s['P']
    pw = ((st >> 8) & 31) if bit(i, 7) else s['W']
    p = p6 - 64 if p6 & 32 else p6
    p5 = p6 & 31

    f = {}                                   # flag updates
    newq = q
    nc = None
    y = None

    def merge(sel, unsel):
        return (sel & bm) | (unsel & ~bm & M32)

    def zn(v):
        f['Z'] = int((v & wm) == 0)
        f['N'] = bit(v, w - 1)

    def zn32(v, sel):
        f['Z'] = int((v & sel) == 0)
        f['N'] = bit(v, 31)

    # ---- data movement --------------------------------------------------
    if op in (0, 1):
        x = (A if op == 0 else B) & wm
        y = x
        f['Z'] = int(y == 0)
        f['N'] = bit(y, w - 1)
    elif op in (2, 3):
        x = (A if op == 2 else B) & wm
        y = sext(x, w, 32)
        f['Z'] = int(y == 0)
        f['N'] = bit(y, 31)
    elif op == 0x0E or op == 0x0F:
        src, oth = (A, B) if op == 0x0E else (B, A)
        y = merge(src, oth)
        zn(src)
    elif op == 0x04:
        y = merge(status_read(st, borow), B)
    elif op == 0x05:
        y = merge(q, B)
    elif op in (6, 7):
        x = A if op == 6 else B
        y = merge(x, q)
        newq = merge(x, q)
        zn(x)
    elif op in (0x1C, 0x1D):
        x = A if op == 0x1C else B
        y = merge(x, status_read(st, borow))
        st_new = merge(x, st) & ~RO_BITS
        return y, st_new, q, ({'C', 'Z', 'N', 'V', 'L'} if bwc in (0, 3) else set())
    # ---- logical ----------------------------------------------------------
    elif op in (8, 9):
        x = A if op == 8 else B
        y = merge(~x, x)
        zn(y)
    elif op == 0x3C:
        y = merge(0, B)
        f['Z'], f['N'] = 1, 0
    elif op == 0x3D:
        y = merge(M32 if nflag else 0, B)
        f['Z'] = 1 - nflag
    elif op in (0x3E, 0x3F, 0x40, 0x41):
        r = {0x3E: A | B, 0x3F: A ^ B, 0x40: A & B, 0x41: ~(A ^ B)}[op]
        y = merge(r, B)
        zn(y)
    # ---- single-bit shifts ------------------------------------------------
    elif 0x20 <= op <= 0x3B:
        k = op - 0x20
        up = k >= 16
        dq = bool(k & 2)                      # double precision with Q
        x = A if (k & 1) == 0 else B
        kind = (k >> 2) & 3 if not up else ((k - 16) >> 2) & 3
        xs = x & wm
        qs = q & wm
        if not up:
            fill = [0, 1, lin_m, nflag][kind]
            r = (xs >> 1) | (fill << (w - 1))
            y = merge(r, x)
            if dq:
                newq = merge((qs >> 1) | (bit(xs, 0) << (w - 1)), q)
                f['L'] = bit(qs, 0)
            else:
                f['L'] = bit(xs, 0)
            f['Z'] = int(r == 0)
            f['N'] = [0, 1, bit(r, w - 1), bit(r, w - 1)][kind]
        else:
            fill = [0, 1, lin_m][kind]
            if dq:
                r = ((xs << 1) | bit(qs, w - 1)) & wm
                newq = merge(((qs << 1) | fill) & wm, q)
            else:
                r = ((xs << 1) | fill) & wm
            y = merge(r, x)
            f['L'] = bit(xs, w - 1)
            f['V'] = bit(xs, w - 1) ^ bit(r, w - 1)
            zn(r)
    # ---- prioritize -------------------------------------------------------
    elif op in (0x0C, 0x0D):
        xs = (A if op == 0x0C else B) & wm
        prio = 0
        if xs and not bit(xs, w - 1):
            prio = (w - 1) - (xs.bit_length() - 1)
        y = prio
        f['Z'] = int(xs == 0)
        st = (st & ~0xFF) | prio
    # ---- arithmetic -------------------------------------------------------
    elif op in (0x0A, 0x0B) or 0x10 <= op <= 0x1B or 0x42 <= op <= 0x47:
        if op in (0x0A, 0x0B):                # NEG: 0 + ~X + 1
            x = A if op == 0x0A else B
            a, b, cin, sub, unsel = 0, ~x & M32, 1, True, x
        elif op <= 0x1B:
            k = op - 0x10
            x = A if (k & 1) == 0 else B
            amt = [1, 2, 4][k >> 2]
            if (k >> 1) & 1:                  # INCR
                a, b, cin, sub = x, amt, 0, False
            else:                             # DECR: x + ~amt + 1
                a, b, cin, sub = x, ~amt & M32, 1, True
            unsel = x
        elif op == 0x42:
            a, b, cin, sub, unsel = A, B, 0, False, B
        elif op == 0x43:
            a, b, cin, sub, unsel = A, B, cin_m, False, B
        elif op == 0x44:
            a, b, cin, sub, unsel = A, ~B & M32, 1, True, B
        elif op == 0x46:
            a, b, cin, sub, unsel = B, ~A & M32, 1, True, B
        elif op == 0x45:
            a, b, cin, sub, unsel = A, ~B & M32, cin_m ^ borow, True, B
        else:
            a, b, cin, sub, unsel = B, ~A & M32, cin_m ^ borow, True, B
        r, cout, v = add_flags(a, b, cin, w)
        y = merge(r, unsel)
        zn(r)
        f['V'] = v
        if op in (0x42, 0x43):
            f['C'] = cout
        else:
            f['C'] = cout ^ borow
        nc = nibble_borrows(a, b, cin) if sub else nibble_carries(a, b, cin)
    elif op in (0x48, 0x49, 0x4A, 0x4B):
        x = A if op in (0x48, 0x4A) else B
        ncr = (st >> 24) & 0xFF
        corr = 0
        for k in range(8):
            if bit(ncr, k):
                corr |= 6 << (4 * k)
        msn = 2 * nb - 1
        if op in (0x48, 0x49):
            r, _, _ = add_flags(x, corr, 0, w)
            f['C'] = bit(ncr, msn)
        else:
            r, _, _ = add_flags(x, ~corr & M32, 1, w)
            f['C'] = 1 - (bit(ncr, msn) ^ borow)
        f['V'] = bit(ncr, msn) ^ bit(ncr, msn - 1)
        y = merge(r, x)
        zn(r)
    # ---- multiply ---------------------------------------------------------
    elif op in (0x5B, 0x5C, 0x5E, 0x5F):
        w2 = w + 2
        m2 = (1 << w2) - 1
        signed = op in (0x5E, 0x5F)
        astar = sext(A, w, w2) if signed else (A & wm)
        q1, q0 = bit(q, 1), bit(q, 0)
        if op in (0x5B, 0x5F):                # FIRST: B* = 0, M ignored
            k = [0, 1, -2, -1][(q1 << 1) | q0]
            bstar = 0
        else:
            k = {0: 0, 7: 0, 1: 1, 2: 1, 5: -1, 6: -1, 3: 2, 4: -2}[(q1 << 2) | (q0 << 1) | mflag]
            bstar = sext(B, w, w2)
        fs = (bstar + k * astar) & m2
        y = merge(fs >> 2, B)
        newq = merge(((q & wm) >> 2) | ((fs & 3) << (w - 2)), q)
        f['M'] = q1
    elif op == 0x5D:                          # UMULLAST
        r = add_flags(A, B, 0, w)[0] if mflag else (B & wm)
        y = merge(r, B)
        f['Z'] = int(r == 0)
    # ---- divide -----------------------------------------------------------
    elif op in (0x4E, 0x4F):                  # SDIVFIRST / UDIVFIRST
        bs = B & wm
        qsgn = bit(q, w - 1)
        r = ((bs << 1) | qsgn) & wm
        y = merge(r, B)
        zn(r)
        f['L'] = bit(bs, w - 1)
        if op == 0x4E:
            qb = 1 - (bit(A, w - 1) ^ bit(bs, w - 1))
            newq = merge(((q << 1) | qb) & wm, q)
            f['M'] = qb
            f['S'] = bit(bs, w - 1)
        else:
            newq = merge((q << 1) & wm, q)
            f['M'], f['S'] = 1, 0
    elif op in (0x50, 0x51, 0x54, 0x55, 0x52, 0x56, 0x53, 0x57):
        full = op in (0x52, 0x56)
        ww = 32 if full else w
        wwm = (1 << ww) - 1
        withc = op in (0x56, 0x53, 0x57)
        cin = cin_m if withc else mflag
        addend = (~A & wwm) if mflag else (A & wwm)
        ssum = (B & wwm) + addend + cin
        C = ssum >> ww
        F = ssum & wwm
        fsgn = bit(F, ww - 1)
        f['C'] = C
        qsgn = bit(q, w - 1)
        if op == 0x50:                        # SDIVSTEP
            qb = 1 - (bit(A, w - 1) ^ fsgn)
            r = ((F << 1) | qsgn) & wm
            newq = merge(((q << 1) | qb) & wm, q)
            f['M'], f['L'] = qb, fsgn
            zn(r)
        elif op == 0x51:                      # SDIVLAST1
            r = F
            newq = merge(((q << 1) | 1) & wm, q)
            f['M'] = 1 - (fsgn ^ bit(A, w - 1))
            zn(r)
        elif op in (0x54, 0x55):              # UDIVSTEP / UDIVLAST
            esgn = sflag ^ mflag ^ C
            qb = 1 - esgn
            newq = merge(((q << 1) | qb) & wm, q)
            f['M'] = qb
            if op == 0x54:
                r = ((F << 1) | qsgn) & wm
                f['L'] = f['S'] = fsgn
            else:
                r = F
                f['S'] = 0
                f['N'] = esgn
            f['Z'] = int(r == 0)
        elif op == 0x52:                      # MPDIVSTEP1
            r = ((F << 1) | qsgn) & M32
            newq = merge((q << 1) & wm, q)
            f['L'] = fsgn
            f['Z'] = int(r == 0)
        elif op == 0x56:                      # MPDIVSTEP2
            r = ((F << 1) | lin_m) & M32
            f['L'] = fsgn
            f['Z'] = int(r == 0)
        elif op == 0x53:                      # MPSDIVSTEP3
            r = ((F << 1) | lin_m) & wm
            qb = 1 - (bit(A, w - 1) ^ fsgn)
            newq = (q & ~1) | qb
            f['L'], f['M'] = fsgn, qb
            f['Z'] = int(r == 0)
        else:                                 # MPUDIVSTP3
            r = ((F << 1) | lin_m) & wm
            esgn = sflag ^ mflag ^ C
            qb = 1 - esgn
            newq = (q & ~1) | qb
            f['L'] = f['S'] = fsgn
            f['M'] = qb
            f['Z'] = int(r == 0)
        y = r if full else merge(r, B)
    elif op == 0x5A:                          # SDIVLAST2
        dsign = bit(q, w - 1) ^ sflag
        if dsign:
            r = add_flags(B, ~A & M32, 1, w)[0]
        else:
            r = add_flags(B, A, 0, w)[0]
        y = merge(r, B)
        f['Z'] = int(r == 0) if sflag else 0
    elif op in (0x58, 0x59):                  # REMCORR / QUOCORR
        cond = zflag ^ nflag ^ sflag
        if op == 0x58:
            if cond and not mflag:
                r, c, v = add_flags(B, A, 0, w)
            elif cond:
                r, c, v = add_flags(B, ~A & M32, 1, w)
            else:
                r, c, v = add_flags(B, 0, 0, w)
            f['C'] = c
        else:
            if cond and not mflag:
                r, c, v = add_flags(B, M32, 0, w)
            elif cond:
                r, c, v = add_flags(B, 1, 0, w)
            else:
                r, c, v = add_flags(B, 0, 0, w)
            f['C'], f['V'] = c, v
        y = merge(r, B)
    # ---- format 2: N-bit shifts, rotates --------------------------------
    elif op in (0x60, 0x61, 0x62, 0x63):
        x = A if op in (0x60, 0x62) else B
        if p >= 0:
            y = (x << p) & M32
        else:
            fill = bit(x, 31) if op in (0x60, 0x61) else 0
            y = x >> -p
            if fill:
                y |= (M32 << (32 + p)) & M32
        f['Z'] = int(y == 0)
        f['N'] = bit(y, 31)
    elif op in (0x64, 0x65):
        x = A if op == 0x64 else B
        y = ((x << p5) | (x >> (32 - p5))) & M32 if p5 else x
        f['Z'] = int(y == 0)
        f['N'] = bit(y, 31)
    # ---- bit manipulation -------------------------------------------------
    elif op in (0x68, 0x69, 0x6A, 0x6B):
        x = A if op in (0x68, 0x6A) else B
        y = x | (1 << p5) if op in (0x68, 0x69) else x & ~(1 << p5) & M32
        f['Z'] = 0 if op in (0x68, 0x69) else 1
        f['N'] = bit(y, 31)
    elif op in (0x66, 0x67, 0x7E):
        x = {0x66: A, 0x67: B, 0x7E: status_read(st, borow)}[op]
        y = bit(x, p5) ^ bit(p6, 5)
        f['Z'] = int(y == 0)
        f['L'] = y
    elif op in (0x6C, 0x6D):
        if op == 0x6C:
            st = (st | (1 << p5)) & ~RO_BITS
        else:
            st = st & ~(1 << p5) & ~RO_BITS
        y = status_read(st, borow)
    # ---- field logical ----------------------------------------------------
    elif op in (0x6E, 0x6F, 0x71, 0x73, 0x75, 0x77, 0x79):
        sel = field_mask(p5, pw)
        r = {0x6E: ~B, 0x6F: B, 0x71: ~A, 0x73: A, 0x75: A | B, 0x77: A ^ B, 0x79: A & B}[op]
        y = (r & sel) | (B & ~sel & M32)
        zn32(y, sel)
    elif op in (0x70, 0x72, 0x74, 0x76, 0x78, 0x7A, 0x7B):
        x = B if op == 0x7B else A
        if p >= 0:
            xs = (x << p) & M32
            sel = field_mask(p, pw)
        else:
            k = -p
            xs = ((x >> k) | (x << (32 - k))) & M32
            sel = field_mask(0, pw)
        r = {0x70: ~xs, 0x72: xs, 0x74: xs | B, 0x76: xs ^ B, 0x78: xs & B,
             0x7A: xs, 0x7B: xs}[op]
        base = 0 if op in (0x7A, 0x7B) else B
        y = (r & sel) | (base & ~sel & M32)
        zn32(y, sel)
    elif op in (0x7C, 0x7D):
        hi, lo = (A, B) if op == 0x7C else (B, A)
        v64 = (hi << 32) | lo
        k = p % 64
        rot = ((v64 << k) | (v64 >> (64 - k))) & ((1 << 64) - 1) if k else v64
        y = rot & field_mask(0, pw)
        f['Z'] = int(y == 0)
        f['N'] = bit(y, 31)
    elif op == 0x7F:
        y = field_mask(p5, pw)
        if bit(p6, 5):
            y = ~y & M32
    else:
        raise ValueError('undefined opcode %02x' % op)

    y &= M32
    for k, v in f.items():
        st = (st & ~(1 << FLAG_BIT[k])) | (v << FLAG_BIT[k])
    if nc is not None:
        st = (st & 0x00FFFFFF) | (nc << 24)
    st &= ~RO_BITS
    return y, st, newq & M32, {k for k in f if k in 'CZNVL'}


def parity(x):
    return bin(x).count('1') & 1


def py_of(y):
    return sum(parity((y >> 8 * k) & 0xFF) << k for k in range(4))


def st_pins(st):
    return (bit(st, B_L) << 4) | (bit(st, B_V) << 3) | (bit(st, B_N) << 2) | (bit(st, B_Z) << 1) | bit(st, B_C)


class Alu:
    def __init__(self, slave=False):
        self.st = 0
        self.q = 0
        self.slave = slave

    def step(self, s):
        y, st_new, q_new, aff = execute(self.st, self.q, s)
        # status pins: ALU status for the flags the instruction affects when
        # RS is LOW and HOLD is not, else the register
        pins = st_pins(self.st)
        if not s['RS'] and not s['HOLD']:
            alu = st_pins(st_new)
            for k, b in (('C', 0), ('Z', 1), ('N', 2), ('V', 3), ('L', 4)):
                if k in aff:
                    pins = (pins & ~(1 << b)) | (bit(alu, b) << b)
        perr = 0
        for k in range(4):
            perr |= parity((s['DA'] >> 8 * k) & 0xFF) ^ bit(s['PA'], k)
            perr |= parity((s['DB'] >> 8 * k) & 0xFF) ^ bit(s['PB'], k)
        py = py_of(y)
        en_y = not s['OEY_n']
        oe_y = en_y and not self.slave
        oe_c = not self.slave
        force = s['FORCE']

        def pin(oe, b, own, ext):
            return own if (oe and not (force >> b) & 1) else ext

        ypin = pin(oe_y, 0, y, s['Y_x'])
        pypin = pin(oe_y, 1, py, s['PY_x'])
        stpin = pin(oe_c, 2, pins, s['ST_x'])
        perrpin = pin(oe_c, 3, perr, s['PERR_x'])
        mserr = int((en_y and (ypin != y or pypin != py)) or stpin != pins or perrpin != perr)
        out = dict(Y=y, Y_oe=int(oe_y), PY=py, ST=pins, ST_oe=int(oe_c), PERR=perr,
                   PERR_oe=int(oe_c), MSERR=mserr)
        if not s['HOLD']:
            self.st, self.q = st_new, q_new
        return out


FIELDS = 'I DA DB PA PB P W BOROW MCIN MLINK MM RS HOLD OEY_n SLAVE FORCE Y_x PY_x ST_x PERR_x'.split()
OUTS = 'Y Y_oe PY ST ST_oe PERR PERR_oe MSERR'.split()
CFIELDS = 'I DA DB PA PB P W BOROW MCIN MLINK MM RS HOLD OEY_n FAULT'.split()


def good_parity(x):
    return py_of(x)


def pick(rng, chip):
    op = rng.randrange(128)
    while op in UNDEFINED_OPS:
        op = rng.randrange(128)

    def word():
        r = rng.random()
        if r < 0.15:
            return rng.choice([0, M32, 0x80000000, 0x7FFFFFFF, 1, 0xFF, 0x80, 0x8000, 0x800000])
        if r < 0.35:                          # BCD-looking operands
            return int(''.join(rng.choice('0123456789') for _ in range(8)), 16)
        if r < 0.45:
            return rng.getrandbits(rng.choice([4, 8, 12, 16, 24]))
        return rng.getrandbits(32)

    da, db = word(), word()
    s = dict(I=(rng.randrange(4) << 7) | op, DA=da, DB=db,
             PA=good_parity(da) ^ (rng.getrandbits(4) if rng.random() < 0.05 else 0),
             PB=good_parity(db) ^ (rng.getrandbits(4) if rng.random() < 0.05 else 0),
             P=rng.randrange(64), W=rng.randrange(32), BOROW=rng.getrandbits(1),
             MCIN=rng.getrandbits(1), MLINK=rng.getrandbits(1), MM=int(rng.random() < 0.3),
             RS=int(rng.random() < 0.3), HOLD=int(rng.random() < 0.05),
             OEY_n=int(rng.random() < 0.2), Y_x=rng.getrandbits(32), PY_x=rng.getrandbits(4),
             ST_x=rng.getrandbits(5), PERR_x=rng.getrandbits(1))
    return s


def program_lines(rng):
    """A short realistic sequence (multiply, divide, BCD add/sub) whose
    operands come from previous results, so the chained steps are hit."""
    nb = rng.choice([1, 2, 3, 4])
    bw = nb & 3
    w = 8 * nb
    a = rng.getrandbits(w)
    b = rng.getrandbits(w)
    seq = []
    kind = rng.choice(['umul', 'smul', 'udiv', 'sdiv', 'bcd'])
    if kind in ('umul', 'smul'):
        seq.append((0x3C, None, 'Y'))                 # ZERO -> B
        seq.append((0x06, a, None))                   # LOADQ-A
        seq.append((0x5B if kind == 'umul' else 0x5F, b, 'B'))
        for _ in range(w // 2 - 1):
            seq.append((0x5C if kind == 'umul' else 0x5E, b, 'B'))
        if kind == 'umul':
            seq.append((0x5D, b, 'B'))
        seq.append((0x05, None, None))
    elif kind in ('udiv', 'sdiv'):
        b = b or 1
        seq.append((0x06, a, None))
        seq.append((0x3C if kind == 'udiv' else 0x3D, None, 'Y'))
        seq.append((0x4F if kind == 'udiv' else 0x4E, b, 'B'))
        for _ in range(w - 1):
            seq.append((0x54 if kind == 'udiv' else 0x50, b, 'B'))
        if kind == 'udiv':
            seq.append((0x55, b, 'B'))
        else:
            seq.append((0x51, b, 'B'))
            seq.append((0x5A, b, 'B'))
        seq.append((0x58, b, 'B'))
        seq.append((0x05, None, None))
    else:
        da = int(''.join(rng.choice('0123456789') for _ in range(2 * nb)), 16)
        db = int(''.join(rng.choice('0123456789') for _ in range(2 * nb)), 16)
        op = rng.choice([0x42, 0x44, 0x46, 0x43, 0x45, 0x12, 0x10, 0x0A])
        seq.append((op, da, db))
        seq.append((0x48 if op in (0x42, 0x43, 0x12) else 0x4A, 'Y', None))
    return bw, seq


def gen(cycles, seed, pair=False):
    rng = random.Random(seed)
    chip = Alu()
    line = 0
    pending = []
    last_y = 0
    while line < cycles:
        if not pending and rng.random() < 0.02:
            bw, seq = program_lines(rng)
            for op, da, db in seq:
                pending.append((bw, op, da, db))
        s = pick(rng, chip)
        if pending:
            bw, op, da, db = pending.pop(0)
            s['I'] = (bw << 7) | op
            s['HOLD'] = 0
            if da == 'Y':
                s['DA'] = last_y
            elif da is not None:
                s['DA'] = da
            if db == 'Y' or db == 'B':
                s['DB'] = last_y
            elif db is not None:
                s['DB'] = db
            s['PA'], s['PB'] = good_parity(s['DA']), good_parity(s['DB'])
        if pair:
            s['FAULT'] = (1 << rng.randrange(32)) if rng.random() < 0.03 else 0
            print(' '.join('%x' % s[k] for k in CFIELDS))
            out = chip.step(dict(s, SLAVE=0, FORCE=0, Y_x=0, PY_x=0, ST_x=0, PERR_x=0))
        else:
            s['SLAVE'] = int(rng.random() < 0.15)
            s['FORCE'] = rng.getrandbits(4) if rng.random() < 0.05 else 0
            chip.slave = bool(s['SLAVE'])
            probe = Alu(slave=chip.slave)
            probe.st, probe.q = chip.st, chip.q
            pout = probe.step(dict(s, FORCE=0))
            if s['SLAVE'] and rng.random() < 0.9:       # a master's values on the pins
                s['Y_x'], s['PY_x'], s['ST_x'], s['PERR_x'] = pout['Y'], pout['PY'], pout['ST'], pout['PERR']
            out = chip.step(s)
            print(' '.join('%x' % s[k] for k in FIELDS))
        last_y = out['Y']
        line += 1


def read_lines(path):
    with open(path) as f:
        return [l.split() for l in f if l.strip() and not l.startswith('#')]


def check(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    chip = Alu()
    bad = 0
    names = OUTS + ['STATUS', 'Q']
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        s = {k: int(v, 16) for k, v in zip(FIELDS, sl)}
        chip.slave = bool(s['SLAVE'])
        out = chip.step(s)
        want = [out[k] for k in OUTS] + [chip.st, chip.q]
        got = [None if 'x' in v else int(v, 16) for v in tl]
        diff = [(a, b, c) for a, b, c in zip(names, want, got) if b != c]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29332 line %d (I=%03x): %s' % (n, s['I'], ', '.join(
                    '%s want %x got %s' % (a, b, 'x' if c is None else '%x' % c) for a, b, c in diff)))
    if len(S) != len(T):
        print('am29332: %d stimulus lines, %d trace lines' % (len(S), len(T)))
        bad += 1
    print('am29332: %d cycles, %d mismatches' % (len(T), bad))
    return 1 if bad else 0


def pair_step(master, slave, s):
    ms = dict(s, SLAVE=0, FORCE=0, Y_x=0, PY_x=0, ST_x=0, PERR_x=0)
    mout = master.step(ms)
    ss = dict(s, DA=s['DA'] ^ s['FAULT'], SLAVE=1, FORCE=0,
              Y_x=mout['Y'] if mout['Y_oe'] else 0, PY_x=mout['PY'] if mout['Y_oe'] else 0,
              ST_x=mout['ST'], PERR_x=mout['PERR'])
    sout = slave.step(ss)
    return mout, sout


def cgen(cycles, seed):
    gen(cycles, seed, pair=True)


def ccheck(stim, trace):
    S, T = read_lines(stim), read_lines(trace)
    master, slave = Alu(), Alu(slave=True)
    bad = errs = 0
    names = OUTS + ['SLAVE_MSERR']
    for n, (sl, tl) in enumerate(zip(S, T), 1):
        s = {k: int(v, 16) for k, v in zip(CFIELDS, sl)}
        mout, sout = pair_step(master, slave, s)
        want = [mout[k] for k in OUTS] + [sout['MSERR']]
        errs += sout['MSERR']
        got = [None if 'x' in v else int(v, 16) for v in tl]
        diff = [(a, b, c) for a, b, c in zip(names, want, got) if b != c]
        if diff:
            bad += 1
            if bad <= 10:
                print('am29332 pair line %d: %s' % (n, ', '.join(
                    '%s want %x got %s' % (a, b, 'x' if c is None else '%x' % c) for a, b, c in diff)))
    print('am29332 master/slave: %d cycles, %d mismatches (%d slave errors)' % (len(T), bad, errs))
    return 1 if bad else 0


# ---------------------------------------------------------------- selftest
def run(chip, bw, op, da=0, db=0, **kw):
    s = dict(I=(bw << 7) | op, DA=da, DB=db, PA=good_parity(da), PB=good_parity(db), P=0, W=0,
             BOROW=0, MCIN=0, MLINK=0, MM=0, RS=1, HOLD=0, OEY_n=0, SLAVE=0, FORCE=0,
             Y_x=0, PY_x=0, ST_x=0, PERR_x=0)
    s.update(kw)
    return chip.step(s)['Y']


def selftest():
    errors = 0

    def expect(what, got, want):
        nonlocal errors
        if got != want:
            errors += 1
            print('selftest %s: got %x want %x' % (what, got, want))

    # Appendix B: 1-byte unsigned multiply 65h * 48h = 1C68h
    c = Alu()
    ys = [run(c, 1, 0x06, 0x65), run(c, 1, 0x5B, 0x48, 0x00), run(c, 1, 0x5C, 0x48, 0x12),
          run(c, 1, 0x5C, 0x48, 0x16), run(c, 1, 0x5C, 0x48, 0xE1), run(c, 1, 0x5D, 0x48, 0x1C),
          run(c, 1, 0x05)]
    for got, want in zip(ys[1:], [0x12, 0x16, 0xE1, 0x1C, 0x1C, 0x68]):
        expect('Appendix B multiply', got & 0xFF, want)
    # Appendix B: 1-byte unsigned divide 75h / 02h
    c = Alu()
    run(c, 1, 0x06, 0x75)
    b = 0
    want = [0x00, 0xFD, 0xFF, 0x03, 0x02, 0x01, 0xFE, 0x01, 0xFF]
    ops = [0x4F] + [0x54] * 7 + [0x55]
    for op, wv in zip(ops, want):
        b = run(c, 1, op, 0x02, b) & 0xFF
        expect('Appendix B divide step %02x' % op, b, wv)
    expect('Appendix B divide N', bit(c.st, B_N), 1)
    expect('Appendix B remainder', run(c, 1, 0x58, 0x02, 0xFF) & 0xFF, 0x01)
    expect('Appendix B quotient', run(c, 1, 0x05) & 0xFF, 0x3A)
    # Appendix A: BCD additions (16-bit), nibble carries and corrections
    for a, b, cin, nc, res in ((0x44, 0x44, 0, 0x0, 0x88), (0x45, 0x45, 0, 0x1, 0x90),
                               (0x48, 0x48, 0, 0x1, 0x96), (0x48, 0x58, 0, 0x3, 0x106),
                               (0x428, 0x568, 0, 0x1, 0x996), (0x428, 0x578, 0, 0x7, 0x1006),
                               (0x35, 0x64, 1, 0x3, 0x100), (0x37, 0x68, 1, 0x3, 0x106),
                               (0x37, 0x58, 1, 0x1, 0x96)):
        c = Alu()
        c.st = cin << B_C
        y = run(c, 2, 0x43, a, b)
        expect('nibble carries %x+%x' % (a, b), (c.st >> 24) & 0xF, nc)
        expect('BCD sum %x+%x' % (a, b), run(c, 2, 0x48, y) & 0xFFFF, res)
    for a, b, nb, res in ((5, 3, 0, 2), (5, 5, 0, 0), (3, 5, 3, 0x98)):
        c = Alu()
        y = run(c, 1, 0x44, a, b)
        expect('nibble borrows %x-%x' % (a, b), (c.st >> 24) & 3, nb)
        expect('BCD difference %x-%x' % (a, b), run(c, 1, 0x4A, y) & 0xFF, res)
    # Field examples (Instruction Manual)
    c = Alu()
    for op, p, a, b, want in ((0x78, 3, 0x7215180F, 0x8FCE1372, 0x80880072),
                              (0x74, 0x3C, 0x71723FED, 0x82CE1509, 0xD7DF37FF),
                              (0x76, 3, 0x7215180F, 0x8FCE1372, 0x1F66D30A),
                              (0x76, 0x3C, 0x71723FED, 0x82CE1509, 0x55D936F7),
                              (0x7A, 3, 0x72151805, 0, 0x90A8C028),
                              (0x72, 3, 0x72151805, 0x8FCE1372, 0x90A8C02A),
                              (0x72, 0x3C, 0x71723FED, 0x82CE1509, 0xD71723FE),
                              (0x70, 2, 0x12345678, 0x9ABCDEF2, 0xB72EA61E),
                              (0x70, 0x3E, 0x12345678, 0x9ABCDEF0, 0xFB72EA61),
                              (0x7B, 3, 0, 0x8FCE1372, 0x7E709B90),
                              (0x7B, 0x3C, 0, 0x71723FED, 0xD71723FE)):
        expect('field %02x p=%x' % (op, p), run(c, 0, op, a, b, P=p, W=0), want)
    expect('PASS-MASK 8,10', run(c, 0, 0x7F, P=10, W=8), 0x0003FC00)
    expect('PRIOR-A example', run(c, 3, 0x0C, 0x4B220000), 2)
    c.st = 0x0300 | 0x39                  # STATUS<7:0> = -7, STATUS<12:8> = 3
    expect('XORF-A status p,w', run(c, 3, 0x77 - 1, 0x6E2117AB | 0, 0x1C28CA49, I=(3 << 7) | 0x76),
           (0x1C28CA49 & ~7) | ((((0x6E2117AB >> 7) | (0x6E2117AB << 25)) ^ 0x1C28CA49) & 7))

    # Whole programs against Python arithmetic, every byte width
    rng = random.Random(7)
    for _ in range(400):
        nb = rng.choice([1, 2, 3, 4])
        bw = nb & 3
        w = 8 * nb
        a, b = rng.getrandbits(w), rng.getrandbits(w)
        for signed in (0, 1):
            c = Alu()
            run(c, bw, 0x06, a)
            p = run(c, bw, 0x5F if signed else 0x5B, b, 0)
            for _ in range(w // 2 - 1):
                p = run(c, bw, 0x5E if signed else 0x5C, b, p)
            if not signed:
                p = run(c, bw, 0x5D, b, p)
            lo = run(c, bw, 0x05) & ((1 << w) - 1)
            prod = ((p & ((1 << w) - 1)) << w) | lo
            if signed:
                sa = a - (1 << w) if a >> (w - 1) else a
                sb = b - (1 << w) if b >> (w - 1) else b
                want = (sa * sb) & ((1 << 2 * w) - 1)
            else:
                want = a * b
            expect('%s multiply %d-bit %x*%x' % ('signed' if signed else 'unsigned', w, a, b), prod, want)
        d = b or 1
        # unsigned divide
        c = Alu()
        run(c, bw, 0x06, a)
        r = run(c, bw, 0x3C, 0, 0)
        r = run(c, bw, 0x4F, d, r)
        for _ in range(w - 1):
            r = run(c, bw, 0x54, d, r)
        r = run(c, bw, 0x55, d, r)
        if bit(c.st, B_N):                    # QUOCORR note 2: N LOW ends the divide
            r = run(c, bw, 0x58, d, r)
        r &= (1 << w) - 1
        qq = run(c, bw, 0x05) & ((1 << w) - 1)
        expect('unsigned divide %d-bit %x/%x quotient' % (w, a, d), qq, a // d)
        expect('unsigned divide %d-bit %x/%x remainder' % (w, a, d), r, a % d)
        # signed divide (Table 11-2)
        sa = a - (1 << w) if a >> (w - 1) else a
        sd = d - (1 << w) if d >> (w - 1) else d
        if sa == -(1 << (w - 1)) and sd == -1:
            continue                          # quotient overflows
        c = Alu()
        run(c, bw, 0x06, a)
        r = run(c, bw, 0x3D, 0, 0)
        r = run(c, bw, 0x4E, d, r)
        for _ in range(w - 1):
            r = run(c, bw, 0x50, d, r)
        r = run(c, bw, 0x51, d, r)
        if bit(c.st, B_Z):
            qq = run(c, bw, 0x05) & ((1 << w) - 1)
            rem = 0
        else:
            run(c, bw, 0x5A, d, r)
            qq = run(c, bw, 0x05)
            qq = run(c, bw, 0x59, 0, qq) & ((1 << w) - 1)
            rem = run(c, bw, 0x58, d, r) & ((1 << w) - 1)
        tq = abs(sa) // abs(sd) * (1 if (sa < 0) == (sd < 0) else -1)
        tr = sa - tq * sd
        expect('signed divide %d-bit %d/%d quotient' % (w, sa, sd), qq, tq & ((1 << w) - 1))
        expect('signed divide %d-bit %d/%d remainder' % (w, sa, sd), rem, tr & ((1 << w) - 1))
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
