"""Values wider than 64 bits for circ.py circuits.

Logisim's wires and arithmetic stop at 64 bits, so a wide value (Wd) is a
list of parts (net, width), lowest first. Operations work on 64-bit words:
adders and subtractors chain their carries, comparators combine from the
top word down, and a shift by a variable distance picks each output word
from two input words (a multiplexer on distance / 64) and joins them with
two 64-bit shifters (distance % 64).
"""


class Wd:
    def __init__(self, parts):
        self.parts = [(n, w) for n, w in parts if w > 0]

    @property
    def w(self):
        return sum(w for _, w in self.parts)


def of(net, w):
    return Wd([(net, w)])


def const(c, v, w):
    parts, lo = [], 0
    while lo < w:
        cw = min(64, w - lo)
        parts.append((c.const((v >> lo) & ((1 << cw) - 1), cw), cw))
        lo += cw
    return Wd(parts)


def zero(c, w):
    return const(c, 0, w)


def cat(*xs):
    """Concatenate, lowest part first."""
    return Wd([p for x in xs for p in x.parts])


def sl(c, x, lo, hi):
    """Bits lo..hi of x."""
    out, o = [], 0
    for n, w in x.parts:
        a, b = max(lo, o), min(hi, o + w - 1)
        if a <= b:
            if a == o and b == o + w - 1:
                out.append((n, w))
            else:
                out.append((c.bits(n, w, [(a - o, b - o)])[0], b - a + 1))
        o += w
    return Wd(out)


def net(c, x):
    """x (at most 64 bits) as one net."""
    assert x.w <= 64, x.w
    if len(x.parts) == 1:
        return x.parts[0][0]
    return c.join([n for n, _ in x.parts], [w for _, w in x.parts])


def bit(c, x, b):
    return net(c, sl(c, x, b, b))


def words(c, x):
    """x as 64-bit words (the last one may be narrower): [(net, width)]."""
    return [(net(c, sl(c, x, lo, min(lo + 63, x.w - 1))), min(64, x.w - lo))
            for lo in range(0, x.w, 64)]


def aligned(c, x):
    return Wd(words(c, x))


def is_zero(c, n):
    return n in c.consts and n.endswith('x0')


def mux(c, sel, xs, selw=None):
    ws = [words(c, x) for x in xs]
    assert len({x.w for x in xs}) == 1, [x.w for x in xs]
    out = []
    for i in range(len(ws[0])):
        ins, cw = [w[i][0] for w in ws], ws[0][i][1]
        if all(n == ins[0] for n in ins):
            out.append((ins[0], cw))
        else:
            out.append((c.mux(sel, ins, width=cw, selw=selw), cw))
    return Wd(out)


def gate(c, kind, *xs):
    ws = [words(c, x) for x in xs]
    return Wd([(c.gate(kind + ' Gate', [w[i][0] for w in ws], width=ws[0][i][1]), ws[0][i][1])
               for i in range(len(ws[0]))])


def inv(c, x):
    return Wd([(c.NOT(n, width=w), w) for n, w in words(c, x)])


def add(c, x, y, sub=False, cin=None, cout=False):
    """x + y (or x - y, cin then a borrow); with cout, (sum, carry)."""
    assert x.w == y.w, (x.w, y.w)
    a, b = words(c, x), words(c, y)
    out, carry = [], cin
    for i, ((na, w), (nb, _)) in enumerate(zip(a, b)):
        o = c.tmp('s')
        conn = dict(a=na, b=nb, out=o)
        if carry is not None:
            conn['cin'] = carry
        carry = None
        if i < len(a) - 1 or cout:
            carry = conn['cout'] = c.tmp('c')
        c.add('Subtractor' if sub else 'Adder', [('width', w)], **conn)
        out.append((o, w))
    return (Wd(out), carry) if cout else Wd(out)


def neg(c, x):
    return add(c, zero(c, x.w), x, sub=True)


def _cmp(c, a, b, w, signed, ports):
    outs = {p: c.tmp(p) for p in ports}
    c.add('Comparator', [('width', w), ('mode', 'twosComplement' if signed else 'unsigned')],
          a=a, b=b, **outs)
    return [outs[p] for p in ports]


def nz(c, x):
    """x != 0."""
    bits = []
    for n, w in words(c, x):
        if is_zero(c, n):
            continue
        bits.append(n if w == 1 else c.NOT(_cmp(c, n, c.const(0, w), w, False, ['eq'])[0]))
    if not bits:
        return c.const(0)
    return bits[0] if len(bits) == 1 else c.OR(*bits)


def eq(c, x, y):
    a, b = words(c, x), words(c, y)
    e = [_cmp(c, na, nb, w, False, ['eq'])[0] for (na, w), (nb, _) in zip(a, b)]
    return e[0] if len(e) == 1 else c.AND(*e)


def gt(c, x, y, signed=False):
    """x > y (two's complement when signed)."""
    a, b = words(c, x), words(c, y)
    acc = None
    for i, ((na, w), (nb, _)) in enumerate(zip(a, b)):
        s = signed and i == len(a) - 1
        if acc is None:
            acc = _cmp(c, na, nb, w, s, ['gt'])[0]
        else:
            g, e = _cmp(c, na, nb, w, s, ['gt', 'eq'])
            acc = c.OR(g, c.AND(e, acc))
    return acc


def shifter(c, x, dist, w, kind):
    o = c.tmp('sh')
    c.add('Shifter', [('width', w), ('shift', kind)], out=o, dist=dist, **{'in': x})
    return o


def _dist(c, n, nw):
    """(n // 64 or None, n % 64 as 6 bits)."""
    if nw > 6:
        q, r = c.bits(n, nw, [(6, nw - 1), (0, 5)])
        return q, r
    return None, n if nw == 6 else c.join([n, c.const(0, 6 - nw)], [nw, 6 - nw])


def _words64(c, x):
    ws = []
    for n, w in words(c, x):
        if is_zero(c, n):
            ws.append(None)
        elif w < 64:
            ws.append(c.join([n, c.const(0, 64 - w)], [w, 64 - w]))
        else:
            ws.append(n)
    return ws


def _shift(c, x, n, nw, left):
    W = _words64(c, x)
    K = len(W)
    q, r = _dist(c, n, nw)
    nq = 1 << (nw - 6) if nw > 6 else 1
    nr = [None]

    def notr():
        if nr[0] is None:
            nr[0] = c.NOT(r, width=6)
        return nr[0]

    def pick(js):
        ins = [W[j] if 0 <= j < K else None for j in js]
        if all(v is None for v in ins):
            return None
        if len(ins) == 1:
            return ins[0]
        z = c.const(0, 64)
        return c.mux(q, [v if v is not None else z for v in ins], width=64, selw=nw - 6)
    out = []
    for i in range(K):
        s = -1 if left else 1
        A = pick([i + s * qq for qq in range(nq)])
        B = pick([i + s * (qq + 1) for qq in range(nq)])
        terms = []
        if A is not None:
            terms.append(shifter(c, A, r, 64, 'll' if left else 'lr'))
        if B is not None:
            if left:      # (B >> 1) >> (63 - r): the bits B moves up into this word
                b1 = c.join([c.bits(B, 64, [(1, 63)])[0], c.const(0)], [63, 1])
                terms.append(shifter(c, b1, notr(), 64, 'lr'))
            else:         # (B << 1) << (63 - r)
                b1 = c.join([c.const(0), c.bits(B, 64, [(0, 62)])[0]], [1, 63])
                terms.append(shifter(c, b1, notr(), 64, 'll'))
        if not terms:
            out.append(c.const(0, 64))
        else:
            out.append(terms[0] if len(terms) == 1 else c.OR(*terms, width=64))
    return sl(c, Wd([(o, 64) for o in out]), 0, x.w - 1)


def shl(c, x, n, nw):
    """x << n (n: nw-bit net), same width as x."""
    return _shift(c, x, n, nw, True)


def shr(c, x, n, nw):
    """x >> n, logical, same width as x."""
    return _shift(c, x, n, nw, False)


def dropped(c, x, n, nw):
    """Whether x >> n drops any 1 bit (x & ((1 << n) - 1) != 0)."""
    W = _words64(c, x)
    q, r = _dist(c, n, nw)
    nr = c.NOT(r, width=6) if any(w is not None for w in W) else None
    terms = []
    qw = nw - 6
    for j, Wj in enumerate(W):
        if Wj is None or (q is None and j > 0) or (q is not None and j >= 1 << qw):
            continue
        b1 = c.join([c.const(0), c.bits(Wj, 64, [(0, 62)])[0]], [1, 63])
        low = c.NOT(_cmp(c, shifter(c, b1, nr, 64, 'll'), c.const(0, 64), 64, False, ['eq'])[0])
        if q is None:
            terms.append(low)
            continue
        g, e = _cmp(c, q, c.const(j, qw), qw, False, ['gt', 'eq'])
        whole = c.NOT(_cmp(c, Wj, c.const(0, 64), 64, False, ['eq'])[0])
        terms.append(c.OR(c.AND(g, whole), c.AND(e, low)))
    if not terms:
        return c.const(0)
    return terms[0] if len(terms) == 1 else c.OR(*terms)


def high1(c, x_net, w, present=True):
    """(present, index) of the highest 1 bit of an at-most-64-bit net
    (index alone without present)."""
    i = c.tmp('fi')
    conn = dict(index=i, **{'in': x_net})
    if present:
        conn['present'] = c.tmp('fp')
    c.add('BitFinder', [('width', w), ('type', 'high1')], **conn)
    return (conn['present'], i) if present else i
