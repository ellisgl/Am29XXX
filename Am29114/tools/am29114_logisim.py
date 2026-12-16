#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29114 (logisim/am29114.circ), block level.

One subcircuit per RTL module (rtl/am29114_<unit>.v). The instruction decode
is a ROM addressed by CS, IEN and I3-0, filled by simulating
rtl/am29114_decode.v in iverilog over every input. The interrupt latches are
cross-coupled NOR set/reset latches: set by INT LOW; reset by INT HIGH while
the bit's interrupt register bit, RESET or IM (level mode: transparent) is
HIGH. Am29114_CLK (../../Am29114_CLK/tools) reuses all of this with the
clocked latch register.

The test runs the reference model's random stimulus (tools/am29114_model.py
gen) in Logisim. Each cycle is four vector rows, in the order of
tb/tb_am29114.v: the control pins, INT as INTA_n (a pulse), INT as INTB_n
(outputs checked), then the rising CP edge. The clocked part skips the INTA_n
row. An unchecked reset cycle leads in.

Usage: LOGISIM_JAR=... am29114_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29114_model as model  # noqa: E402

RTL = os.path.join(HERE, '..', 'rtl')
# decode outputs in ROM order (LSB first): name, width
DEC = [('MCLR', 1), ('CHSR', 1), ('CCIR', 1), ('MK_OP', 2), ('IS_OP', 2), ('IR_OP', 2),
       ('D_oe', 1), ('RD_SEL', 2)]
DW = sum(w for _, w in DEC)


def decode_table():
    """Simulate rtl/am29114_decode.v over {CS_n, IEN_n, I}."""
    tb = r'''
module t;
  reg CS_n, IEN_n; reg [3:0] I;
  wire MCLR, CHSR, CCIR, D_oe; wire [1:0] MK_OP, IS_OP, IR_OP, RD_SEL;
  am29114_decode d(.IEN_n(IEN_n), .CS_n(CS_n), .I(I), .MCLR(MCLR), .CHSR(CHSR), .CCIR(CCIR),
    .MK_OP(MK_OP), .IS_OP(IS_OP), .IR_OP(IR_OP), .D_oe(D_oe), .RD_SEL(RD_SEL));
  integer a;
  initial for (a = 0; a < 64; a = a + 1) begin
    {CS_n, IEN_n, I} = a; #1;
    $display("%0d %0d", a, {RD_SEL, D_oe, IR_OP, IS_OP, MK_OP, CCIR, CHSR, MCLR});
  end
endmodule
'''
    with tempfile.TemporaryDirectory() as d:
        src, vvp = os.path.join(d, 't.v'), os.path.join(d, 't.vvp')
        open(src, 'w').write(tb)
        subprocess.run(['iverilog', '-g2012', '-o', vvp, src, os.path.join(RTL, 'am29114_decode.v')],
                       check=True)
        out = subprocess.run(['vvp', '-n', vvp], check=True, capture_output=True, text=True).stdout
    w = dict(tuple(int(x) for x in line.split()) for line in out.split('\n') if len(line.split()) == 2)
    return [w[a] for a in range(64)]


def decode(p):
    c = p.circuit('am29114_decode', 'instruction decode')
    c.input('IEN_n'), c.input('CS_n'), c.input('I', 4)
    for n, w in DEC:
        c.output(n, w)
    c.rom(c.join(['I', 'IEN_n', 'CS_n'], [4, 1, 1]), 'W', 6, DW, decode_table(), label='DECODE')
    parts, lo = [], 0
    for n, w in DEC:
        parts.append((lo, lo + w - 1))
        lo += w
    for (n, w), net in zip(DEC, c.bits('W', DW, parts)):
        c.add('Buffer', [('width', w)], out=n, **{'in': net})
    return c


def intr_latches(p, clocked):
    name = 'am29114_clk_intr_latches' if clocked else 'am29114_intr_latches'
    c = p.circuit(name, 'interrupt latches')
    if clocked:
        c.input('CP')
    c.input('IM'), c.input('RESET'), c.input('INT_n', 8), c.input('IR', 8), c.output('REQ', 8)
    want = c.NOT('INT_n', width=8)
    if clocked:                     # REQ = IM ? ~INT : ~INT | CATCH & ~(IR | RESET)
        clr = c.OR('IR', c.join(['RESET'] * 8, [1] * 8), width=8)
        keep = c.OR(want, c.AND('CATCH', c.NOT(clr, width=8), width=8), width=8)
        c.mux('IM', [keep, want], out='REQ', width=8)
        c.add('Register', [('width', 8)], label='CATCH', q='CATCH', d='REQ', clk='CP')
    else:                           # NOR set/reset latches; S and R never overlap
        rs = c.OR('IR', c.join(['RESET'] * 8, [1] * 8), c.join(['IM'] * 8, [1] * 8), width=8)
        r = c.AND('INT_n', c.NOT(want, width=8), rs, width=8)
        qn = c.tmp('qn')
        c.NOR(r, qn, out='REQ', width=8)
        c.NOR(want, 'REQ', out=qn, width=8)
    return c


def onehot(c, sel):
    return c.mux(sel, [c.const(1 << k, 8) for k in range(8)], width=8)


def bitop(c, op, cur, d):
    """00 keep, 01 bit set, 10 bit clear, 11 load."""
    return c.mux(op, [cur, c.OR(cur, d, width=8), c.AND(cur, c.NOT(d, width=8), width=8), d],
                 width=8)


def intr_register(p):
    c = p.circuit('am29114_intr_register', 'interrupt register')
    for n, w in (('CP', 1), ('IM', 1), ('REQ', 8), ('CLR_ALL', 1), ('CCIR', 1), ('HS', 8),
                 ('OP', 2), ('D', 8), ('ACK', 1), ('VEC', 3)):
        c.input(n, w)
    c.output('IR', 8)
    base = c.OR('REQ', c.mux('IM', ['IR', c.const(0, 8)], width=8), width=8)
    c1 = c.mux('CCIR', [base, c.AND(base, c.NOT('HS', width=8), width=8)], width=8)
    c2 = bitop(c, 'OP', c1, 'D')
    c3 = c.mux('ACK', [c2, c.AND(c2, c.NOT(onehot(c, 'VEC'), width=8), width=8)], width=8)
    c.add('Register', [('width', 8)], label='IREG', q='IR',
          d=c.mux('CLR_ALL', [c3, c.const(0, 8)], width=8), clk='CP')
    return c


def mask_register(p):
    c = p.circuit('am29114_mask_register', 'mask register')
    c.input('CP'), c.input('CLR_ALL'), c.input('OP', 2), c.input('D', 8), c.output('MK', 8)
    c.add('Register', [('width', 8)], label='MASK', q='MK',
          d=c.mux('CLR_ALL', [bitop(c, 'OP', 'MK', 'D'), c.const(0, 8)], width=8), clk='CP')
    return c


def in_service_register(p):
    c = p.circuit('am29114_in_service_register', 'in-service register')
    for n, w in (('CP', 1), ('CLR_ALL', 1), ('CHSR', 1), ('HS', 8), ('ACK', 1), ('VEC', 3),
                 ('OP', 2), ('D', 8)):
        c.input(n, w)
    c.output('IS', 8)
    c1 = c.mux('CHSR', ['IS', c.AND('IS', c.NOT('HS', width=8), width=8)], width=8)
    c2 = c.mux('ACK', [c1, c.OR(c1, onehot(c, 'VEC'), width=8)], width=8)
    c.add('Register', [('width', 8)], label='ISR', q='IS',
          d=c.mux('CLR_ALL', [bitop(c, 'OP', c2, 'D'), c.const(0, 8)], width=8), clk='CP')
    return c


def dbus_mux(p):
    c = p.circuit('am29114_dbus_mux', 'D bus mux')
    c.input('SEL', 2), c.input('MK', 8), c.input('IS', 8), c.input('IR', 8), c.output('D_out', 8)
    c.mux('SEL', [c.const(0, 8), 'MK', 'IS', 'IR'], out='D_out', width=8)
    return c


def encoder(c, x, present, index):
    c.add('BitFinder', [('width', 8), ('type', 'high1')], present=present, index='idx_' + index,
          **{'in': x})
    c.mux(present, [c.const(0, 3), 'idx_' + index], out=index, width=3)


def request_encoder(p):
    c = p.circuit('am29114_request_encoder', 'request priority encoder')
    c.input('IR', 8), c.input('MK', 8), c.output('DET'), c.output('V', 3)
    encoder(c, c.AND('IR', c.NOT('MK', width=8), width=8), 'DET', 'V')
    return c


def output_register(p):
    c = p.circuit('am29114_output_register', 'vector output register')
    c.input('CP'), c.input('V', 3), c.output('OUT', 3)
    c.add('Register', [('width', 3)], label='VOUT', q='OUT', d='V', clk='CP')
    return c


def service_encoder(p):
    c = p.circuit('am29114_service_encoder', 'in-service encoder and delay')
    c.input('CP'), c.input('IS', 8), c.input('PD'), c.input('CASIN1')
    for n, w in (('ANY_NOW', 1), ('ANY', 1), ('S', 3), ('CI1', 1), ('HS', 8)):
        c.output(n, w)
    encoder(c, 'IS', 'ANY_NOW', 's_now')
    now = c.join(['s_now', 'ANY_NOW'], [3, 1])
    c.add('Register', [('width', 4)], label='DLY', q='DLY', d=now, clk='CP')
    c.add('Register', [('width', 1)], label='CI1D', q='CI1D', d='CASIN1', clk='CP')
    sel = c.mux('PD', [now, 'DLY'], width=4)
    s, a = c.bits(sel, 4, [(0, 2), (3, 3)])
    c.add('Buffer', [('width', 3)], out='S', **{'in': s})
    c.add('Buffer', [('width', 1)], out='ANY', **{'in': a})
    c.mux('PD', ['CASIN1', 'CI1D'], out='CI1')
    en = c.AND('ANY', c.NOT('CI1'))
    c.AND(onehot(c, 'S'), c.join([en] * 8, [1] * 8), out='HS', width=8)
    return c


def comparator(p):
    c = p.circuit('am29114_comparator', 'comparator')
    c.input('DET'), c.input('V', 3), c.input('ANY'), c.input('S', 3), c.output('PASS')
    c.add('Comparator', [('width', 3), ('mode', 'unsigned')], a='V', b='S', gt='gt')
    c.AND('DET', c.OR(c.NOT('ANY'), 'gt'), out='PASS')
    return c


def vector_enable(p):
    c = p.circuit('am29114_vector_enable', 'vector enable flip-flop')
    c.input('CP'), c.input('DET'), c.input('CASIN2'), c.output('VEN_n')
    c.add('Register', [('width', 1)], label='VEN', q='VEN_n',
          d=c.NAND('DET', c.NOT('CASIN2')), clk='CP')
    return c


def cascade_logic(p):
    c = p.circuit('am29114_cascade_logic', 'interrupt request and cascade logic')
    for n in ('PASS', 'MINTA_n', 'CI1', 'CASIN1', 'CASIN2', 'ANY_NOW', 'DET', 'VEN_n'):
        c.input(n)
    for n in ('MINTR_n', 'CASOUT1', 'CASOUT2', 'V_oe', 'ACK'):
        c.output(n)
    c.NAND('PASS', 'MINTA_n', c.NOT('CI1'), c.NOT('CASIN2'), out='MINTR_n')
    c.OR('ANY_NOW', 'CASIN1', out='CASOUT1')
    c.OR('DET', 'CASIN2', out='CASOUT2')
    c.AND(c.NOT('MINTA_n'), c.NOT('VEN_n'), out='ACK')
    c.add('Buffer', [('width', 1)], out='V_oe', **{'in': 'ACK'})
    return c


PINS_IN = [('CP', 1), ('INT_n', 8), ('IM', 1), ('I', 4), ('IEN_n', 1), ('CS_n', 1),
           ('MINTA_n', 1), ('CASIN1', 1), ('CASIN2', 1), ('RESET', 1), ('PD', 1), ('D_in', 8)]
PINS_OUT = [('D_out', 8), ('D_oe', 1), ('V', 3), ('V_oe', 1), ('VEN_n', 1), ('MINTR_n', 1),
            ('CASOUT1', 1), ('CASOUT2', 1)]


def core(p):
    c = p.circuit('am29114_core', 'core')
    c.input('CP'), c.input('REQ', 8), c.output('IR', 8)
    for n, w in PINS_IN:
        if n not in ('CP', 'INT_n'):
            c.input(n, w)
    for n, w in PINS_OUT:
        c.output(n, w)
    c.sub(decode(p), IEN_n='IEN_n', CS_n='CS_n', I='I', MCLR='mclr', CHSR='chsr', CCIR='ccir',
          MK_OP='mk_op', IS_OP='is_op', IR_OP='ir_op', D_oe='rd_oe', RD_SEL='rd_sel')
    c.AND('rd_oe', c.NOT('RESET'), out='D_oe')  # RESET turns the D driver off
    clr_all = c.OR('RESET', 'mclr')
    c.sub(intr_register(p), CP='CP', IM='IM', REQ='REQ', CLR_ALL=clr_all, CCIR='ccir', HS='hs',
          OP='ir_op', D='D_in', ACK='ack', VEC='V', IR='IR')
    c.sub(mask_register(p), CP='CP', CLR_ALL=clr_all, OP='mk_op', D='D_in', MK='mk')
    c.sub(in_service_register(p), CP='CP', CLR_ALL=clr_all, CHSR='chsr', HS='hs', ACK='ack',
          VEC='V', OP='is_op', D='D_in', IS='is')
    c.sub(dbus_mux(p), SEL='rd_sel', MK='mk', IS='is', IR='IR', D_out='D_out')
    c.sub(request_encoder(p), IR='IR', MK='mk', DET='det', V='vec')
    c.sub(output_register(p), CP='CP', V='vec', OUT='V')
    c.sub(service_encoder(p), CP='CP', IS='is', PD='PD', CASIN1='CASIN1', ANY_NOW='any_now',
          ANY='any', S='svc', CI1='ci1', HS='hs')
    c.sub(comparator(p), DET='det', V='vec', ANY='any', S='svc', PASS='pass')
    c.sub(vector_enable(p), CP='CP', DET='det', CASIN2='CASIN2', VEN_n='VEN_n')
    c.sub(cascade_logic(p), PASS='pass', MINTA_n='MINTA_n', CI1='ci1', CASIN1='CASIN1',
          CASIN2='CASIN2', ANY_NOW='any_now', DET='det', VEN_n='VEN_n', MINTR_n='MINTR_n',
          CASOUT1='CASOUT1', CASOUT2='CASOUT2', V_oe='V_oe', ACK='ack')
    return c


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    lat = dict(IM='IM', RESET='RESET', INT_n='INT_n', IR='ir', REQ='req')
    if clocked:
        lat['CP'] = 'CP'
    t.sub(intr_latches(p, clocked), **lat)
    t.sub(core(p), CP='CP', REQ='req', IR='ir',
          **{n: n for n, _ in PINS_IN + PINS_OUT if n not in ('CP', 'INT_n')})
    return t


def build():
    p = circ.Project('am29114', sim_limit=20000)
    top(p, 'am29114', 'Am29114', False)
    return p


def vectors(cycles=3000, seed=1, clocked=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am29114(clocked)
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = 0xFF
    # Lead-in reset cycle, unchecked: Logisim's registers start at 0 (VEN
    # LOW), the model's VEN flip-flop HIGH; one clock makes them agree.
    lead = model.pins(RESET=1)
    m.step(lead)
    lead = {k: lead[k] for k in model.FIELDS if not k.startswith('INT')}
    v.row(dict(lead, CP=0, INT_n=0xFF)), v.row(dict(lead, CP=1, INT_n=0xFF))
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        pins = {k: s[k] for k in model.FIELDS if not k.startswith('INT')}
        v.row(dict(pins, CP=0, INT_n=prev))                    # control pins
        if not clocked:
            v.row(dict(pins, CP=0, INT_n=s['INTA_n']))         # the pulse
        v.row(dict(pins, CP=0, INT_n=s['INTB_n'], **out))      # outputs checked
        v.row(dict(pins, CP=1, INT_n=s['INTB_n']))
        prev = s['INTB_n']
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am29114.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
