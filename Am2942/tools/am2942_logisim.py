#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2942, block level (logisim/am2942.circ).

As in the RTL, the Am2940's blocks (../../Am2940/tools/am2940_logisim.py)
with the Am2942's own instruction decoder, here a ROM whose contents are
generated from rtl/am2942_decoder.v's equations. The test runs the
reference model's random stimulus (tools/am2942_model.py gen, one chip) in
Logisim, two vector rows per clock cycle.

Usage: LOGISIM_JAR=... am2942_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2940', 'tools'))
sys.path.insert(0, HERE)
import am2940_logisim as a40  # noqa: E402
import am2942_model as model  # noqa: E402
circ = a40.circ

OUTS = ('WR_CR', 'LD_ADDR', 'LD_WCNT', 'AC_REIN', 'WC_REIN', 'AC_CNT', 'WC_CNT')


def decode(i, ie_n):
    """rtl/am2942_decoder.v -> (OUTS..., YSEL)."""
    tc, op, en = i >> 3, i & 7, not ie_n
    o = dict(WR_CR=en and op == 0, LD_ADDR=en and op == 5, LD_WCNT=en and op == 6,
             AC_REIN=en and (op == 4 or (tc and op == 1)),
             WC_REIN=en and (op == 4 or (tc and op == 7)),
             AC_CNT=(not en) or (op == 7 if not tc else op not in (1, 4, 5)),
             WC_CNT=(not en) or (op == 7 if not tc else op in (0, 1, 2, 3, 5)))
    if not en:
        ysel = 2 if tc else 3
    elif i in (0, 6, 0xE):
        ysel = 0
    elif i in (1, 8):
        ysel = 1
    elif i in (2, 5, 0xA, 0xD, 0xF):
        ysel = 2
    else:
        ysel = 3
    return [int(bool(o[n])) for n in OUTS] + [ysel]


def table():
    """ROM address {IE_n, I[3:0]}; data {YSEL, WC_CNT .. WR_CR}."""
    t = []
    for a in range(32):
        v = decode(a & 15, a >> 4)
        t.append(sum(b << k for k, b in enumerate(v[:7])) | v[7] << 7)
    return t


def decoder(p):
    c = p.circuit('am2942_decoder', 'decoder')
    c.input('I', 4), c.input('IE_n')
    for n in OUTS:
        c.output(n)
    c.output('YSEL', 2)
    c.rom(c.join(['I', 'IE_n'], [4, 1]), 'word', 5, 9, table(), label='DECODE')
    parts = c.split('word', 9)
    for k, n in enumerate(OUTS):
        c.add('Buffer', out=n, **{'in': parts[k]})
    c.join(parts[7:], [1, 1], out='YSEL')
    return c


PINS_IN = [('CP', 1), ('I', 4), ('IE_n', 1), ('D_in', 8), ('OED_n', 1), ('ACI_n', 1),
           ('WCI_n', 1)]
PINS_OUT = [('D_out', 8), ('D_oe', 1), ('ACO_n', 1), ('WCO_n', 1), ('DONE_out', 1)]


def build():
    p = circ.Project('am2942')
    t = p.circuit('am2942', 'Am2942')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(decoder(p), I='I', IE_n='IE_n', WR_CR='wr_cr', LD_ADDR='ld_addr', LD_WCNT='ld_wcnt',
          AC_REIN='ac_rein', WC_REIN='wc_rein', AC_CNT='ac_cnt', WC_CNT='wc_cnt', YSEL='ysel')
    d3 = t.bits('D_in', 8, [(0, 2)])[0]
    t.sub(a40.control_register(p), CP='CP', LOAD='wr_cr', D=d3, CR='cr')
    cr0, cr1, cr2 = t.split('cr', 3)
    mode = t.join([cr0, cr1], [1, 1])
    reg = a40.register(p)
    t.sub(reg, CP='CP', LOAD='ld_addr', D='D_in', Q='ar')
    t.sub(reg, CP='CP', LOAD='ld_wcnt', D='D_in', Q='wcr')
    t.sub(a40.address_counter(p), CP='CP', LD_D='ld_addr', LD_AR='ac_rein', CNT='ac_cnt',
          DOWN=cr2, D='D_in', AR='ar', ACI_n='ACI_n', AC='ac', ACO_n='ACO_n')
    t.sub(a40.word_counter(p), CP='CP', LD_D='ld_wcnt', LD_WCR='wc_rein', CNT='wc_cnt',
          MODE=mode, D='D_in', WCR='wcr', WCI_n='WCI_n', WC='wc', WCO_n='WCO_n')
    t.sub(a40.transfer_complete(p), MODE=mode, WCI_n='WCI_n', WC='wc', WCR='wcr', AC='ac',
          DONE_out='DONE_out')
    t.sub(a40.data_mux(p), YSEL='ysel', CR='cr', WC='wc', AC='ac', Y='D_out')
    t.NOT('OED_n', out='D_oe')
    return p


def vectors(cycles=4000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed, 1)
    chips = [model.Chip()]
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    for line in buf.getvalue().split('\n')[:-1]:
        i, ie_n, d, oed_n, aci_n, wci_n = [int(x, 16) for x in line.split()]
        t = model.cycle(chips, i, ie_n, d, oed_n, aci_n, wci_n)
        ins = dict(I=i, IE_n=ie_n, D_in=d, OED_n=oed_n, ACI_n=aci_n, WCI_n=wci_n)
        outs = dict(D_oe=t['D_oe'], ACO_n=t['ACO_n'], WCO_n=t['WCO_n'], DONE_out=t['DONE'])
        if t['D_oe']:
            outs['D_out'] = t['D_out']
        v.row(dict(ins, CP=0, **outs))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2942.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
