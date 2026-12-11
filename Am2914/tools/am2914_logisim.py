#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2914 (logisim/am2914.circ), block level.

One subcircuit per RTL module (rtl/am2914_<unit>.v). The microinstruction
decode is a ROM addressed by IE and I3-0. Its contents come from simulating
rtl/am2914_decode.v in iverilog over every input; two flag bits mark where F
follows PASS ALL and K follows the vector clear enable. The interrupt latches
are cross-coupled NOR set/reset latches (set by P LOW, reset while LB is
HIGH or the bit is being cleared and P is HIGH). Am2914_CLK
(../../Am2914_CLK/tools) reuses all of this with clocked latches.

The test runs the reference model's random stimulus (tools/am2914_model.py
gen) in Logisim. Each cycle is six vector rows, in the order of
tb/tb_am2914.v: IE HIGH (no clears), the new instruction and buses, IE, LB,
then P (outputs checked), then the rising CP edge.

Usage: LOGISIM_JAR=... am2914_logisim.py [--no-test] [CYCLES [SEED]]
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
import am2914_model as model  # noqa: E402

RTL = os.path.join(HERE, '..', 'rtl')
# decode outputs in ROM order (LSB first): name, width
DEC = [('ABC', 3), ('OE_M', 1), ('FG', 2), ('OE_S_n', 1), ('LM', 2), ('JK', 2), ('DE', 2),
       ('NR', 2), ('S', 1), ('H', 1)]


def decode_table():
    """Simulate rtl/am2914_decode.v for every IE, I, PASS_ALL and VCE. Returns
    the ROM words: the decode outputs with PASS_ALL = VCE = 0, plus bit 17
    (F follows PASS ALL) and bit 18 (K follows VCE)."""
    tb = r'''
module t;
  reg IE_n, PA, VCE; reg [3:0] I;
  wire [2:0] ABC; wire OE_M, OE_S_n, S, H; wire [1:0] FG, LM, JK, DE, NR;
  am2914_decode d(.IE_n(IE_n), .I(I), .PASS_ALL(PA), .VCE(VCE), .ABC(ABC), .OE_M(OE_M),
    .FG(FG), .OE_S_n(OE_S_n), .LM(LM), .JK(JK), .DE(DE), .NR(NR), .S(S), .H(H));
  integer a;
  initial for (a = 0; a < 128; a = a + 1) begin
    {VCE, PA, IE_n, I} = a; #1;
    $display("%0d %0d", a, {H, S, NR, DE, JK, LM, OE_S_n, FG, OE_M, ABC});
  end
endmodule
'''
    with tempfile.TemporaryDirectory() as d:
        src, vvp = os.path.join(d, 't.v'), os.path.join(d, 't.vvp')
        open(src, 'w').write(tb)
        subprocess.run(['iverilog', '-g2012', '-o', vvp, src, os.path.join(RTL, 'am2914_decode.v')],
                       check=True)
        out = subprocess.run(['vvp', '-n', vvp], check=True, capture_output=True, text=True).stdout
    w = {}
    for line in out.split('\n'):
        f = line.split()
        if len(f) == 2:
            w[int(f[0])] = int(f[1])
    f_bit, k_bit = 1 << 5, 1 << 9                     # FG[1] (F) and JK[0] (K)
    table = []
    for a in range(32):
        base, pa, vce = w[a], w[a | 32], w[a | 64]
        assert pa & ~f_bit == base & ~f_bit and vce & ~k_bit == base & ~k_bit
        assert not base & f_bit or pa & f_bit         # F, K only ever turn on
        table.append(base | ((pa ^ base) and 1 << 17) | ((vce ^ base) and 1 << 18))
    return table


def decode(p):
    c = p.circuit('am2914_decode', 'decode')
    c.input('IE_n'), c.input('I', 4), c.input('PASS_ALL'), c.input('VCE')
    for n, w in DEC:
        c.output(n, w)
    c.rom(c.join(['I', 'IE_n'], [4, 1]), 'W', 5, 19, decode_table(), label='DECODE')
    lo = 0
    parts = []
    for n, w in DEC:
        parts.append((lo, lo + w - 1))
        lo += w
    nets = c.bits('W', 19, parts + [(17, 17), (18, 18)])
    out = dict(zip([n for n, _ in DEC], nets))
    f_pa, k_vce = nets[-2], nets[-1]
    for n, w in DEC:
        if n == 'FG':
            g, f = c.split(out['FG'], 2)
            c.join([g, c.OR(f, c.AND(f_pa, 'PASS_ALL'))], [1, 1], out='FG')
        elif n == 'JK':
            k, j = c.split(out['JK'], 2)
            c.join([c.OR(k, c.AND(k_vce, 'VCE')), j], [1, 1], out='JK')
        else:
            c.add('Buffer', [('width', w)], out=n, **{'in': out[n]})
    return c


def intr_latches(p, clocked):
    name = 'am2914_clk_intr_latches' if clocked else 'am2914_intr_latches'
    c = p.circuit(name, 'interrupt latches')
    c.input('CP'), c.input('LB'), c.input('P_n', 8), c.input('CLR', 8), c.output('INR', 8)
    want = c.NOT('P_n', width=8)
    if clocked:                     # lat = LB ? ~P : ~P | catch & ~CLR; catch, INR on CP
        keep = c.AND('CATCH', c.NOT('CLR', width=8), width=8)
        lat = c.mux('LB', [c.OR(want, keep, width=8), want], width=8)
        c.add('Register', [('width', 8)], label='CATCH', q='CATCH', d=lat, clk='CP')
    else:                           # per bit: a NOR set/reset latch, as in Figure 1
        # S = NOT P; R = P & (LB | CLR). S and R are never both HIGH, so the
        # latch is set-dominant and LB HIGH makes it follow NOT P.
        # R takes both P and NOT(NOT P): it drops as fast as S rises and rises
        # only after S has fallen, so S and R never overlap (no oscillation).
        r = c.AND('P_n', c.NOT(want, width=8), c.OR(c.join(['LB'] * 8, [1] * 8), 'CLR', width=8),
                  width=8)
        qn = c.tmp('qn')
        c.NOR(r, qn, out='LAT', width=8)
        c.NOR(want, 'LAT', out=qn, width=8)
        lat = 'LAT'
    c.add('Register', [('width', 8)], label='INR', q='INR',
          d=c.AND(lat, c.NOT('CLR', width=8), width=8), clk='CP')
    return c


def mask_register(p):
    c = p.circuit('am2914_mask_register', 'mask register')
    c.input('CP'), c.input('ABC', 3), c.input('MB', 8), c.output('MK', 8)
    hold = 'MK'
    cand = [c.const(0xFF, 8), c.const(0, 8), c.AND('MK', c.NOT('MB', width=8), width=8), 'MB',
            hold, hold, hold, c.OR('MK', 'MB', width=8)]
    c.add('Register', [('width', 8)], label='MASK', q='MK', d=c.mux('ABC', cand, width=8),
          clk='CP')
    return c


def priority_encoder(p):
    c = p.circuit('am2914_priority_encoder', 'priority encoder')
    c.input('INR', 8), c.input('MK', 8), c.output('DET'), c.output('V', 3)
    r = c.AND('INR', c.NOT('MK', width=8), width=8)
    c.add('BitFinder', [('width', 8), ('type', 'high1')], present='DET', index='idx', **{'in': r})
    c.mux('DET', [c.const(0, 3), 'idx'], out='V', width=3)
    return c


def clear_control(p):
    c = p.circuit('am2914_clear_control', 'clear control')
    c.input('JK', 2), c.input('OE_M'), c.input('MK', 8), c.input('M_in', 8), c.input('X', 3)
    c.output('CLR', 8)
    onehot = c.mux('X', [c.const(1 << k, 8) for k in range(8)], width=8)
    mb = c.mux('OE_M', ['M_in', 'MK'], width=8)
    sel = c.mux('JK', [c.const(0, 8), onehot, mb, c.const(0xFF, 8)], width=8)
    # The latches are level sensitive, so a clear must not glitch (a runt
    # reset makes a NOR latch ring): it starts 12 gate delays after JK leaves
    # 00, once the selected clear has settled, and ends as soon as JK is 00.
    nz = c.OR(*c.split('JK', 2))
    late = nz
    for _ in range(12):
        late = c.add_buf(late)
    en = c.AND(nz, late)
    c.AND(sel, c.join([en] * 8, [1] * 8), out='CLR', width=8)
    return c


def vector_hold(p):
    c = p.circuit('am2914_vector_hold', 'vector hold')
    c.input('CP'), c.input('NR', 2), c.input('V', 3), c.input('PASS_ALL')
    c.output('X', 3), c.output('VCE')
    r, n = c.split('NR', 2)
    c.add('Register', [('width', 3)], label='VHR', q='X', d='V', clk='CP', en=n)
    c.add('Register', [('width', 1)], label='VCEF', q='VCE',
          d=c.mux('NR', [c.const(0), 'VCE', 'PASS_ALL', 'VCE']), clk='CP')
    return c


def status_register(p):
    c = p.circuit('am2914_status_register', 'status register')
    c.input('CP'), c.input('FG', 2), c.input('GE_n'), c.input('SB', 3), c.input('V', 3)
    c.output('ST', 3), c.output('PASS')
    c.add('Adder', [('width', 3)], a='V', b=c.const(1, 3), out='vp1')
    sb = c.mux('GE_n', ['SB', c.const(0, 3)], width=3)
    c.add('Register', [('width', 3)], label='STATUS', q='ST',
          d=c.mux('FG', [c.const(0, 3), 'ST', 'vp1', sb], width=3), clk='CP')
    c.add('Comparator', [('width', 3), ('mode', 'unsigned')], a='V', b='ST', gt='gt', eq='eq')
    c.OR('gt', 'eq', out='PASS')
    return c


def group_enable(p):
    c = p.circuit('am2914_group_enable', 'lowest group enabled')
    c.input('CP'), c.input('LM', 2), c.input('GAR_n'), c.input('GE_n'), c.input('DET')
    c.input('GAS'), c.input('ID_n'), c.output('GS_n')
    upd = c.expr('GAR_n & ~DET | GAS | ~ID_n')
    c.add('Register', [('width', 1)], label='LGE', q='GS_n',
          d=c.mux('LM', [upd, 'GS_n', 'GAR_n', 'GE_n']), clk='CP')
    return c


def intr_request(p):
    c = p.circuit('am2914_intr_request', 'interrupt request')
    for n in ('CP', 'ID_n', 'DET', 'PASS', 'GS_n', 'S', 'H'):
        c.input(n)
    c.input('DE', 2), c.input('V', 3)
    for n in ('PASS_ALL', 'IR_n', 'RD_n', 'PD', 'V_oe', 'GAS_n', 'SO_n'):
        c.output(n)
    a = c.AND('PASS', 'DET')
    c.AND(a, 'ID_n', out='PASS_ALL')
    c.AND('ID_n', 'GS_n', c.NOT(a), out='RD_n')
    c.OR(c.NOT('GS_n'), a, out='PD')
    c.NAND('PASS_ALL', 'IRE', out='IR_n')
    c.AND('PASS_ALL', c.NOT('S'), out='V_oe')
    c.NAND('V_oe', *c.split('V', 3), out='GAS_n')
    c.add('Register', [('width', 1)], label='IREF', q='IRE',
          d=c.mux('DE', [c.const(0), c.const(1), 'IRE', 'IRE']), clk='CP')
    c.add('Register', [('width', 1)], label='SOF', q='SO_n', d='GAS_n', clk='CP', en='H')
    return c


def core(p):
    c = p.circuit('am2914_core', 'core')
    c.input('CP'), c.input('INR', 8), c.input('I', 4), c.input('IE_n'), c.input('M_in', 8)
    c.input('S_in', 3), c.input('ID_n'), c.input('GAR_n'), c.input('GE_n')
    c.output('CLR', 8)
    for n, w in PINS_OUT:
        c.output(n, w)
    c.sub(decode(p), IE_n='IE_n', I='I', PASS_ALL='pass_all', VCE='vce', ABC='abc', OE_M='M_oe',
          FG='fg', OE_S_n='oe_s_n', LM='lm', JK='jk', DE='de', NR='nr', S='s', H='h')
    c.add('Buffer', [('width', 8)], out='M_out', **{'in': 'mk'})
    mb = c.mux('M_oe', ['M_in', 'mk'], width=8)
    c.sub(mask_register(p), CP='CP', ABC='abc', MB=mb, MK='mk')
    c.sub(priority_encoder(p), INR='INR', MK='mk', DET='det', V='V')
    c.sub(clear_control(p), JK='jk', OE_M='M_oe', MK='mk', M_in='M_in', X='x', CLR='CLR')
    c.sub(vector_hold(p), CP='CP', NR='nr', V='V', PASS_ALL='pass_all', X='x', VCE='vce')
    c.AND(c.NOT('oe_s_n'), c.NOT('GS_n'), out='S_oe')
    sb = c.mux('S_oe', ['S_in', 'S_out'], width=3)
    c.sub(status_register(p), CP='CP', FG='fg', GE_n='GE_n', SB=sb, V='V', ST='S_out',
          PASS='pass')
    c.sub(group_enable(p), CP='CP', LM='lm', GAR_n='GAR_n', GE_n='GE_n', DET='det',
          GAS=c.NOT('GAS_n'), ID_n='ID_n', GS_n='GS_n')
    c.sub(intr_request(p), CP='CP', ID_n='ID_n', DET='det', PASS='pass', GS_n='GS_n', S='s',
          H='h', DE='de', V='V', PASS_ALL='pass_all', IR_n='IR_n', RD_n='RD_n', PD='PD',
          V_oe='V_oe', GAS_n='GAS_n', SO_n='SO_n')
    return c


PINS_IN = [('CP', 1), ('P_n', 8), ('LB', 1), ('I', 4), ('IE_n', 1), ('M_in', 8), ('S_in', 3),
           ('ID_n', 1), ('GAR_n', 1), ('GE_n', 1)]
PINS_OUT = [('M_out', 8), ('M_oe', 1), ('S_out', 3), ('S_oe', 1), ('V', 3), ('V_oe', 1),
            ('IR_n', 1), ('PD', 1), ('RD_n', 1), ('GAS_n', 1), ('GS_n', 1), ('SO_n', 1)]


def top(p, name, title, clocked):
    t = p.circuit(name, title)
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(intr_latches(p, clocked), CP='CP', LB='LB', P_n='P_n', CLR='clr', INR='inr')
    t.sub(core(p), CP='CP', INR='inr', CLR='clr', I='I', IE_n='IE_n', M_in='M_in',
          S_in='S_in', ID_n='ID_n', GAR_n='GAR_n', GE_n='GE_n',
          **{n: n for n, _ in PINS_OUT})
    return t


def build():
    p = circ.Project('am2914', sim_limit=20000)
    top(p, 'am2914', 'Am2914', False)
    return p


def vectors(cycles=3000, seed=1):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    m = model.Am2914()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    prev = dict.fromkeys(model.FIELDS, 0)
    prev.update(P_n=0xFF, IE_n=1, ID_n=1, GAR_n=1, GE_n=1)
    for line in buf.getvalue().split('\n')[:-1]:
        s = dict(zip(model.FIELDS, (int(x, 16) for x in line.split())))
        out = dict(zip(model.OUTS, m.step(s)))
        a = dict(prev, CP=0, IE_n=1)                   # no clears
        b = dict(s, CP=0, IE_n=1, P_n=prev['P_n'], LB=prev['LB'])   # instruction and buses
        c = dict(b, IE_n=s['IE_n'])                    # IE
        d = dict(c, LB=s['LB'])                        # LB before P: no latch race
        v.row(a), v.row(b), v.row(c), v.row(d)
        v.row(dict(s, CP=0, **out))                    # P: outputs checked
        v.row(dict(s, CP=1))
        prev = s
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2914.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
