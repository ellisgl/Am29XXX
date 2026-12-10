#!/usr/bin/env python3
"""Logisim Evolution circuit for Am29338_CLK, block level
(logisim/am29338_clk.circ).

The clocked blocks of rtl/am29338_clk_*.v (pointers, slice RAM, rotate logic
and byte counters on one CLK, with synchronous clears), and the Am29338's
unclocked blocks from ../../Am29338/tools/am29338_logisim.py (byte rotators,
parity checks, full/empty detectors and flags). The test runs the Am29338
model in its clocked reading, one stimulus line per cycle: the inputs with
CLK LOW, then the rising edge, after which the outputs are checked.

Usage: LOGISIM_JAR=... am29338_clk_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am29338', 'tools'))
import am29338_logisim as base  # noqa: E402
circ, model = base.circ, base.model
eq, lt, add = base.eq, base.lt, base.add

PINS_IN = [('CLK', 1)] + [x for x in base.PINS_IN if x[0] not in ('QCLK', 'DQCLK')]


def reg(c, label, q, d, w, clr_n, en=None, init=None):
    """Register on CLK: clear (to init) while clr_n is LOW, else load d when en."""
    nxt = d if en is None else c.mux(en, [q, d], width=w)
    nxt = c.mux(clr_n, [init or c.const(0, w), nxt], width=w)
    c.add('Register', [('width', w)], label=label, q=q, d=nxt, clk='CLK')


def pointer(p):
    c = p.circuit('am29338_clk_pointer', 'pointer')
    c.input('CLK'), c.input('EN_n'), c.input('CLR_n'), c.input('INIT', 6), c.input('ADJ', 3)
    c.output('PTR', 6)
    reg(c, 'PTR', 'PTR', add(c, 'PTR', c.join(['ADJ', c.const(0, 3)], [3, 3]), 6), 6, 'CLR_n',
        en=c.NOT('EN_n'), init='INIT')
    return c


def slice_ram(p):
    c = p.circuit('am29338_clk_slice_ram', 'slice_ram 32 x 9')
    c.input('CLK'), c.input('WE'), c.input('WADDR', 5), c.input('D', 9), c.input('RADDR', 5)
    c.output('Q', 9)
    c.add('Decoder', [('select', 5)], sel='WADDR', **{'out%d' % k: 'w%d' % k for k in range(32)})
    rows = []
    for k in range(32):
        rows.append('m%d' % k)
        c.add('Register', [('width', 9)], label='ROW%d' % k, q='m%d' % k, d='D', clk='CLK',
              en=c.AND('WE', 'w%d' % k))
    c.mux('RADDR', rows, out='Q', width=9)
    return c


def memory_slice(p):
    c = p.circuit('am29338_clk_memory_slice', 'memory_slice')
    for n in ('CLK', 'QEN_n', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('POS', 2), c.input('QUEUE_ADJ'), c.input('DEQUEUE_ADJ', 3), c.input('D', 9)
    c.output('Q', 9), c.output('SLICE_FULL'), c.output('SLICE_EMPTY')
    ptr = pointer(p)
    c.sub(ptr, CLK='CLK', EN_n='QEN_n', CLR_n='RESET_n', INIT=c.const(0, 6),
          ADJ=c.join(['QUEUE_ADJ', c.const(0, 2)], [1, 2]), PTR='QPTR')
    c.sub(ptr, CLK='CLK', EN_n='DQEN_n', CLR_n=c.AND('RESET_n', 'RXMIT_n'),
          INIT=c.join(['POS', c.const(0, 4)], [2, 4]), ADJ='DEQUEUE_ADJ', PTR='DPTR')
    qa = c.bits('QPTR', 6, [(0, 4)])[0]
    da = c.bits('DPTR', 6, [(0, 4)])[0]
    c.sub(slice_ram(p), CLK='CLK', WE=c.expr('~QEN_n & QUEUE_ADJ & RESET_n'), WADDR=qa, D='D',
          RADDR=da, Q='Q')
    c.sub(base.full_empty_detector(p), QPTR='QPTR', DPTR='DPTR', SLICE_FULL='SLICE_FULL',
          SLICE_EMPTY='SLICE_EMPTY')
    return c


def queue_rotate_logic(p):
    c = p.circuit('am29338_clk_queue_rotate_logic', 'queue_rotate_logic')
    c.input('CLK'), c.input('QEN_n'), c.input('RESET_n'), c.input('BQ', 2), c.input('BSW', 2)
    c.output('SLICE_EN', 4), c.output('BYTE_EN', 4), c.output('ROT', 2), c.output('SWAP', 2)
    n = c.mux(eq(c, 'BQ', 0, 2), [c.join(['BQ', c.const(0)], [2, 1]), c.const(4, 3)], out='N',
              width=3)
    n2 = c.bits(n, 3, [(0, 1)])[0]
    reg(c, 'R', 'ROT', add(c, 'ROT', n2, 2), 2, 'RESET_n', en=c.NOT('QEN_n'))
    se, be = [], []
    for s in range(4):
        i = add(c, c.const(s, 2), 'ROT', 2, 'Subtractor')
        se.append(lt(c, c.join([i, c.const(0)], [2, 1]), n, 3))
        j = c.XOR(c.const(s, 2), 'BSW', width=2)
        be.append(lt(c, c.join([j, c.const(0)], [2, 1]), n, 3))
    c.join(se, [1] * 4, out='SLICE_EN')
    c.join(be, [1] * 4, out='BYTE_EN')
    c.add('Buffer', [('width', 2)], out='SWAP', **{'in': 'BSW'})
    return c


def dequeue_rotate_logic(p):
    c = p.circuit('am29338_clk_dequeue_rotate_logic', 'dequeue_rotate_logic')
    for n in ('CLK', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('BDQ', 4), c.output('ADJ', 12), c.output('ROT', 2)
    m = c.mux(eq(c, 'BDQ', 0, 4), [c.join(['BDQ', c.const(0)], [4, 1]), c.const(16, 5)],
              out='M', width=5)
    m2 = c.bits(m, 5, [(0, 1)])[0]
    reg(c, 'R', 'R', add(c, 'R', m2, 2), 2, c.AND('RESET_n', 'RXMIT_n'), en=c.NOT('DQEN_n'))
    m3 = add(c, m, c.const(3, 5), 5)
    adjs = []
    for s in range(4):
        k = c.join([add(c, c.const(s, 2), 'R', 2, 'Subtractor'), c.const(0, 3)], [2, 3])
        up = c.bits(add(c, m3, k, 5, 'Subtractor'), 5, [(2, 4)])[0]  # ceil((m - k) / 4)
        adjs.append(c.mux(lt(c, k, m, 5), [c.const(0, 3), up], width=3))
    c.join(adjs, [3] * 4, out='ADJ')
    add(c, c.const(0, 2), 'R', 2, 'Subtractor', out='ROT')
    return c


def byte_count(p):
    c = p.circuit('am29338_clk_byte_count', 'byte_count')
    for n in ('CLK', 'QEN_n', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('BQ', 2), c.input('BDQ', 4), c.output('CNT', 7)
    nq = c.mux(eq(c, 'BQ', 0, 2), [c.join(['BQ', c.const(0, 5)], [2, 5]), c.const(4, 7)],
               width=7)
    nd = c.mux(eq(c, 'BDQ', 0, 4), [c.join(['BDQ', c.const(0, 3)], [4, 3]), c.const(16, 7)],
               width=7)
    reg(c, 'QC', 'QC', add(c, 'QC', nq, 7), 7, 'RESET_n', en=c.NOT('QEN_n'))
    reg(c, 'DC', 'DC', add(c, 'DC', nd, 7), 7, c.AND('RESET_n', 'RXMIT_n'), en=c.NOT('DQEN_n'))
    add(c, 'QC', 'DC', 7, 'Subtractor', out='CNT')
    return c


def build():
    p = circ.Project('am29338_clk')
    t = p.circuit('am29338_clk', 'Am29338_CLK')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in base.PINS_OUT:
        t.output(n, w)
    t.sub(queue_rotate_logic(p), CLK='CLK', QEN_n='QEN_n', RESET_n='RESET_n', BQ='BQ',
          BSW='BSW', SLICE_EN='slice_en', BYTE_EN='byte_en', ROT='qrot', SWAP='qswap')
    par = base.parity_check(p)
    t.sub(par, D='D', P='PD', EN='byte_en', ERR='PDERR')
    d, pd = t.bits('D', 32, [(8 * i, 8 * i + 7) for i in range(4)]), t.split('PD', 4)
    t.join([x for i in range(4) for x in (d[i], pd[i])], [8, 1] * 4, out='din')
    rot = base.byte_rotator(p)
    t.sub(rot, IN='din', ROT='qrot', SWAP='qswap', OUT='dslice')
    t.sub(dequeue_rotate_logic(p), CLK='CLK', DQEN_n='DQEN_n', RESET_n='RESET_n',
          RXMIT_n='RXMIT_n', BDQ='BDQ', ADJ='dadj', ROT='drot')
    ms = memory_slice(p)
    lanes = t.bits('dslice', 36, [(9 * i, 9 * i + 8) for i in range(4)])
    sen = t.split('slice_en', 4)
    adj = t.bits('dadj', 12, [(3 * i, 3 * i + 2) for i in range(4)])
    for i in range(4):
        t.sub(ms, CLK='CLK', QEN_n='QEN_n', DQEN_n='DQEN_n', RESET_n='RESET_n',
              RXMIT_n='RXMIT_n', POS='POS', QUEUE_ADJ=sen[i], DEQUEUE_ADJ=adj[i], D=lanes[i],
              Q='q%d' % i, SLICE_FULL='sf%d' % i, SLICE_EMPTY='se%d' % i)
    t.join(['q%d' % i for i in range(4)], [9] * 4, out='qslice')
    t.sub(rot, IN='qslice', ROT='drot', SWAP=t.const(0, 2), OUT='yout')
    y = t.bits('yout', 36, [(9 * i, 9 * i + 7) for i in range(4)])
    py = t.bits('yout', 36, [(9 * i + 8, 9 * i + 8) for i in range(4)])
    t.join(y, [8] * 4, out='Y')
    t.join(py, [1] * 4, out='PY')
    t.sub(par, D='Y', P='PY', EN=t.const(15, 4), ERR='PYERR')
    t.sub(byte_count(p), CLK='CLK', QEN_n='QEN_n', DQEN_n='DQEN_n', RESET_n='RESET_n',
          RXMIT_n='RXMIT_n', BQ='BQ', BDQ='BDQ', CNT='CNT')
    t.sub(base.flag_generate(p, 'full', 'FULL', 'A_FULL'),
          SLICE_FULL=t.join(['sf%d' % i for i in range(4)], [1] * 4),
          FULL='FULL', A_FULL='A_FULL')
    t.sub(base.flag_generate(p, 'empty', 'EMPTY', 'A_EMPTY'),
          SLICE_EMPTY=t.join(['se%d' % i for i in range(4)], [1] * 4),
          EMPTY='EMPTY', A_EMPTY='A_EMPTY')
    t.NOT('OE_n', out='Y_oe')
    return p


def vectors(cycles=3000, seed=1):
    chip = model.Am29338()
    v = circ.Vectors(PINS_IN + base.PINS_OUT, seq=True)
    for s in base.stimulus(cycles, seed, clk=True):
        ins = {k: s[k] for k in ('D', 'PD', 'BQ', 'BSW', 'QEN_n', 'BDQ', 'DQEN_n', 'OE_n',
                                 'RESET_n', 'RXMIT_n', 'POS')}
        _, fin, _ = chip.step(s)
        v.row(dict(ins, CLK=0))
        v.row(dict(ins, CLK=1, **{pin: fin[k] for k, pin in base.FINAL.items()}))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29338_clk.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
