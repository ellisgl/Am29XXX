#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29338, block level
(logisim/am29338.circ).

One subcircuit per RTL module (rtl/am29338_<unit>.v), from registers,
adders, comparators, multiplexers and gates. Each memory slice's 32 x 9 RAM
is 32 row latches (registers with a high-level trigger) written while QCLK
is LOW, as in rtl/am29338_slice_ram.v; the pointer offsets are latches open
while their clear is LOW. The four memory slices share one subcircuit.

The test follows tb/tb_am29338.v, three rows per model line
(tools/am29338_model.py gen): the inputs with both clocks HIGH, the selected
clocks LOW (Y, PY and PYERR checked), both clocks HIGH again (all outputs
checked). When RESET or RXMIT ends, a row first raises it alone, so that the
pointer offsets hold the POS they had (POS is a strap, and in Logisim a
simultaneous change would reach the offset latch before it closes).

Usage: LOGISIM_JAR=... am29338_logisim.py [--no-test] [LINES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29338_model as model  # noqa: E402

PINS_IN = [('QCLK', 1), ('QEN_n', 1), ('DQCLK', 1), ('DQEN_n', 1), ('RESET_n', 1),
           ('RXMIT_n', 1), ('D', 32), ('PD', 4), ('BQ', 2), ('BSW', 2), ('BDQ', 4), ('POS', 2),
           ('OE_n', 1)]
PINS_OUT = [('Y', 32), ('PY', 4), ('Y_oe', 1), ('PDERR', 1), ('PYERR', 1), ('FULL', 1),
            ('A_FULL', 1), ('EMPTY', 1), ('A_EMPTY', 1), ('CNT', 7)]


def eq(c, a, k, w):
    out = c.tmp('eq')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=c.const(k, w), eq=out)
    return out


def lt(c, a, b, w):
    out = c.tmp('lt')
    c.add('Comparator', [('width', w), ('mode', 'unsigned')], a=a, b=b, lt=out)
    return out


def add(c, a, b, w, kind='Adder', out=None):
    out = out or c.tmp('sum')
    c.add(kind, [('width', w)], a=a, b=b, out=out)
    return out


def pointer(p):
    c = p.circuit('am29338_pointer', 'pointer')
    c.input('CLK'), c.input('EN_n'), c.input('CLR_n'), c.input('INIT', 6), c.input('ADJ', 3)
    c.output('PTR', 6)
    nxt = add(c, 'COUNT', c.join(['ADJ', c.const(0, 3)], [3, 3]), 6)
    c.add('Register', [('width', 6)], label='COUNT', q='COUNT', d=nxt, clk='CLK',
          en=c.NOT('EN_n'), clr=c.NOT('CLR_n'))
    c.add('Register', [('width', 6), ('trigger', 'low')], label='OFFSET', q='OFFSET', d='INIT',
          clk='CLR_n')                                   # latch, open while CLR_n LOW
    add(c, 'COUNT', 'OFFSET', 6, out='PTR')
    return c


def slice_ram(p):
    c = p.circuit('am29338_slice_ram', 'slice_ram 32 x 9')
    c.input('WE'), c.input('WADDR', 5), c.input('D', 9), c.input('RADDR', 5), c.output('Q', 9)
    c.add('Decoder', [('select', 5)], sel='WADDR', **{'out%d' % k: 'w%d' % k for k in range(32)})
    rows = []
    for k in range(32):
        rows.append('m%d' % k)
        c.add('Register', [('width', 9), ('trigger', 'high')], label='ROW%d' % k,
              q='m%d' % k, d='D', clk=c.AND('WE', 'w%d' % k))
    c.mux('RADDR', rows, out='Q', width=9)
    return c


def full_empty_detector(p):
    c = p.circuit('am29338_full_empty_detector', 'full_empty_detector')
    c.input('QPTR', 6), c.input('DPTR', 6), c.output('SLICE_FULL'), c.output('SLICE_EMPTY')
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='QPTR', b='DPTR',
          eq='SLICE_EMPTY')
    c.add('Comparator', [('width', 6), ('mode', 'unsigned')], a='QPTR',
          b=c.XOR('DPTR', c.const(0x20, 6), width=6), eq='SLICE_FULL')
    return c


def memory_slice(p):
    c = p.circuit('am29338_memory_slice', 'memory_slice')
    for n in ('QCLK', 'QEN_n', 'DQCLK', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('POS', 2), c.input('QUEUE_ADJ'), c.input('DEQUEUE_ADJ', 3), c.input('D', 9)
    c.output('Q', 9), c.output('SLICE_FULL'), c.output('SLICE_EMPTY')
    ptr = pointer(p)
    c.sub(ptr, CLK='QCLK', EN_n='QEN_n', CLR_n='RESET_n', INIT=c.const(0, 6),
          ADJ=c.join(['QUEUE_ADJ', c.const(0, 2)], [1, 2]), PTR='QPTR')
    c.sub(ptr, CLK='DQCLK', EN_n='DQEN_n', CLR_n=c.AND('RESET_n', 'RXMIT_n'),
          INIT=c.join(['POS', c.const(0, 4)], [2, 4]), ADJ='DEQUEUE_ADJ', PTR='DPTR')
    qa = c.bits('QPTR', 6, [(0, 4)])[0]
    da = c.bits('DPTR', 6, [(0, 4)])[0]
    c.sub(slice_ram(p), WE=c.expr('~QCLK & ~QEN_n & QUEUE_ADJ & RESET_n'), WADDR=qa, D='D',
          RADDR=da, Q='Q')
    c.sub(full_empty_detector(p), QPTR='QPTR', DPTR='DPTR', SLICE_FULL='SLICE_FULL',
          SLICE_EMPTY='SLICE_EMPTY')
    return c


def byte_rotator(p):
    c = p.circuit('am29338_byte_rotator', 'byte_rotator')
    c.input('IN', 36), c.input('ROT', 2), c.input('SWAP', 2), c.output('OUT', 36)
    lanes = c.bits('IN', 36, [(9 * i, 9 * i + 8) for i in range(4)])
    outs = []
    for s in range(4):
        src = c.XOR(add(c, c.const(s, 2), 'ROT', 2, 'Subtractor'), 'SWAP', width=2)
        outs.append(c.mux(src, lanes, width=9))
    c.join(outs, [9] * 4, out='OUT')
    return c


def queue_rotate_logic(p):
    c = p.circuit('am29338_queue_rotate_logic', 'queue_rotate_logic')
    c.input('QCLK'), c.input('QEN_n'), c.input('RESET_n'), c.input('BQ', 2), c.input('BSW', 2)
    c.output('SLICE_EN', 4), c.output('BYTE_EN', 4), c.output('ROT', 2), c.output('SWAP', 2)
    n = c.mux(eq(c, 'BQ', 0, 2), [c.join(['BQ', c.const(0)], [2, 1]), c.const(4, 3)], out='N',
              width=3)
    n2 = c.bits(n, 3, [(0, 1)])[0]
    c.add('Register', [('width', 2)], label='R', q='ROT', d=add(c, 'ROT', n2, 2), clk='QCLK',
          en=c.NOT('QEN_n'), clr=c.NOT('RESET_n'))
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
    c = p.circuit('am29338_dequeue_rotate_logic', 'dequeue_rotate_logic')
    for n in ('DQCLK', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('BDQ', 4), c.output('ADJ', 12), c.output('ROT', 2)
    m = c.mux(eq(c, 'BDQ', 0, 4), [c.join(['BDQ', c.const(0)], [4, 1]), c.const(16, 5)],
              out='M', width=5)
    m2 = c.bits(m, 5, [(0, 1)])[0]
    c.add('Register', [('width', 2)], label='R', q='R', d=add(c, 'R', m2, 2), clk='DQCLK',
          en=c.NOT('DQEN_n'), clr=c.NOT(c.AND('RESET_n', 'RXMIT_n')))
    m3 = add(c, m, c.const(3, 5), 5)
    adjs = []
    for s in range(4):
        k = c.join([add(c, c.const(s, 2), 'R', 2, 'Subtractor'), c.const(0, 3)], [2, 3])
        up = c.bits(add(c, m3, k, 5, 'Subtractor'), 5, [(2, 4)])[0]  # ceil((m - k) / 4)
        adjs.append(c.mux(lt(c, k, m, 5), [c.const(0, 3), up], width=3))
    c.join(adjs, [3] * 4, out='ADJ')
    add(c, c.const(0, 2), 'R', 2, 'Subtractor', out='ROT')
    return c


def parity_check(p):
    c = p.circuit('am29338_parity_check', 'parity_check')
    c.input('D', 32), c.input('P', 4), c.input('EN', 4), c.output('ERR')
    d, pp, en = c.split('D', 32), c.split('P', 4), c.split('EN', 4)
    errs = [c.AND(en[i], c.XOR(*(d[8 * i:8 * i + 8] + [pp[i]]))) for i in range(4)]
    c.OR(*errs, out='ERR')
    return c


def byte_count(p):
    c = p.circuit('am29338_byte_count', 'byte_count')
    for n in ('QCLK', 'QEN_n', 'DQCLK', 'DQEN_n', 'RESET_n', 'RXMIT_n'):
        c.input(n)
    c.input('BQ', 2), c.input('BDQ', 4), c.output('CNT', 7)
    nq = c.mux(eq(c, 'BQ', 0, 2), [c.join(['BQ', c.const(0, 5)], [2, 5]), c.const(4, 7)],
               width=7)
    nd = c.mux(eq(c, 'BDQ', 0, 4), [c.join(['BDQ', c.const(0, 3)], [4, 3]), c.const(16, 7)],
               width=7)
    c.add('Register', [('width', 7)], label='QC', q='QC', d=add(c, 'QC', nq, 7), clk='QCLK',
          en=c.NOT('QEN_n'), clr=c.NOT('RESET_n'))
    c.add('Register', [('width', 7)], label='DC', q='DC', d=add(c, 'DC', nd, 7), clk='DQCLK',
          en=c.NOT('DQEN_n'), clr=c.NOT(c.AND('RESET_n', 'RXMIT_n')))
    add(c, 'QC', 'DC', 7, 'Subtractor', out='CNT')
    return c


def flag_generate(p, name, all_, any_):
    c = p.circuit('am29338_%s_generate' % name, '%s_generate' % name)
    inp = 'SLICE_' + name.upper()
    c.input(inp, 4), c.output(all_), c.output(any_)
    bits = c.split(inp, 4)
    c.AND(*bits, out=all_)
    c.OR(*bits, out=any_)
    return c


def build():
    p = circ.Project('am29338')
    t = p.circuit('am29338', 'Am29338')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(queue_rotate_logic(p), QCLK='QCLK', QEN_n='QEN_n', RESET_n='RESET_n', BQ='BQ',
          BSW='BSW', SLICE_EN='slice_en', BYTE_EN='byte_en', ROT='qrot', SWAP='qswap')
    par = parity_check(p)
    t.sub(par, D='D', P='PD', EN='byte_en', ERR='PDERR')
    d, pd = t.bits('D', 32, [(8 * i, 8 * i + 7) for i in range(4)]), t.split('PD', 4)
    t.join([x for i in range(4) for x in (d[i], pd[i])], [8, 1] * 4, out='din')
    rot = byte_rotator(p)
    t.sub(rot, IN='din', ROT='qrot', SWAP='qswap', OUT='dslice')
    t.sub(dequeue_rotate_logic(p), DQCLK='DQCLK', DQEN_n='DQEN_n', RESET_n='RESET_n',
          RXMIT_n='RXMIT_n', BDQ='BDQ', ADJ='dadj', ROT='drot')
    ms = memory_slice(p)
    lanes = t.bits('dslice', 36, [(9 * i, 9 * i + 8) for i in range(4)])
    sen = t.split('slice_en', 4)
    adj = t.bits('dadj', 12, [(3 * i, 3 * i + 2) for i in range(4)])
    for i in range(4):
        t.sub(ms, QCLK='QCLK', QEN_n='QEN_n', DQCLK='DQCLK', DQEN_n='DQEN_n', RESET_n='RESET_n',
              RXMIT_n='RXMIT_n', POS='POS', QUEUE_ADJ=sen[i], DEQUEUE_ADJ=adj[i], D=lanes[i],
              Q='q%d' % i, SLICE_FULL='sf%d' % i, SLICE_EMPTY='se%d' % i)
    t.join(['q%d' % i for i in range(4)], [9] * 4, out='qslice')
    t.sub(rot, IN='qslice', ROT='drot', SWAP=t.const(0, 2), OUT='yout')
    y = t.bits('yout', 36, [(9 * i, 9 * i + 7) for i in range(4)])
    py = t.bits('yout', 36, [(9 * i + 8, 9 * i + 8) for i in range(4)])
    t.join(y, [8] * 4, out='Y')
    t.join(py, [1] * 4, out='PY')
    t.sub(par, D='Y', P='PY', EN=t.const(15, 4), ERR='PYERR')
    t.sub(byte_count(p), QCLK='QCLK', QEN_n='QEN_n', DQCLK='DQCLK', DQEN_n='DQEN_n',
          RESET_n='RESET_n', RXMIT_n='RXMIT_n', BQ='BQ', BDQ='BDQ', CNT='CNT')
    t.sub(flag_generate(p, 'full', 'FULL', 'A_FULL'),
          SLICE_FULL=t.join(['sf%d' % i for i in range(4)], [1] * 4),
          FULL='FULL', A_FULL='A_FULL')
    t.sub(flag_generate(p, 'empty', 'EMPTY', 'A_EMPTY'),
          SLICE_EMPTY=t.join(['se%d' % i for i in range(4)], [1] * 4),
          EMPTY='EMPTY', A_EMPTY='A_EMPTY')
    t.NOT('OE_n', out='Y_oe')
    return p


FINAL = dict(Y='Y', Y_oe='Y_oe', PY='PY', PYERR='PYERR', PDERR='PDERR', FULL='FULL',
             AFULL='A_FULL', EMPTY='EMPTY', AEMPTY='A_EMPTY', CNT='CNT')


def stimulus(lines, seed, clk=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(lines, seed, clk)
    for line in buf.getvalue().split('\n')[:-1]:
        yield dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))


def vectors(lines=3000, seed=1):
    chip = model.Am29338()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = None
    for s in stimulus(lines, seed):
        ins = {k: s[k] for k in ('D', 'PD', 'BQ', 'BSW', 'QEN_n', 'BDQ', 'DQEN_n', 'OE_n',
                                 'RESET_n', 'RXMIT_n', 'POS')}
        mid, fin, _ = chip.step(s)
        if prev and any(ins[k] > prev[k] for k in ('RESET_n', 'RXMIT_n')):
            # End RESET/RXMIT first: the pointer offsets latch POS as their
            # clear rises, before POS (a strap) may change.
            v.row(dict(prev, QCLK=1, DQCLK=1, RESET_n=ins['RESET_n'], RXMIT_n=ins['RXMIT_n']))
        prev = ins
        v.row(dict(ins, QCLK=1, DQCLK=1))
        v.row(dict(ins, QCLK=1 - s['QP'], DQCLK=1 - s['DQP'], Y=mid['Y'], PY=mid['PY'],
                   PYERR=mid['PYERR']))
        v.row(dict(ins, QCLK=1, DQCLK=1, **{pin: fin[k] for k, pin in FINAL.items()}))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lines = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29338.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(lines, seed)))
