#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am29116, block level
(logisim/am29116.circ).

One subcircuit per RTL module (rtl/am29116_<unit>.v); am29116_core holds
the datapath shared with the Am29117 (../../Am29117/tools/
am29117_logisim.py). The instruction decoder is two ROMs addressed by the
16-bit instruction. Their tables are not retyped from the decoder's case
statement: the generator runs rtl/am29116_decoder.v over all 65536 words in
iverilog and stores what it outputs, so they match the RTL exactly.

The test runs the reference model (tools/am29116_model.py) on its random
stimulus, two rows per cycle (outputs checked with CP LOW). Where the model
leaves Y undefined (undefined instructions, the first cycle of an immediate
one) the expected Y is the RTL's, from tb/tb_am29116.v on the same stimulus:
the data latch can capture that Y, so the model takes it as the RTL's.

Needs iverilog and vvp as well as LOGISIM_JAR and java.

Usage: LOGISIM_JAR=... am29116_logisim.py [--no-test] [CYCLES [SEED]]
"""
import contextlib
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am29116_model as model  # noqa: E402

RTL = os.path.join(ROOT, 'rtl')
BUILD = os.path.join(ROOT, 'build')

# Decoder ROM A: {CIN, ALU_OP, FN, SRC_U, SRC_S, SRC_R}, low field first.
FIELDS_A = [('SRC_R', 4), ('SRC_S', 4), ('SRC_U', 4), ('FN', 3), ('ALU_OP', 4), ('CIN', 2)]
# Decoder ROM B: the enables and status masks.
FIELDS_B = [('VALID', 1), ('IMM', 1), ('TEST', 1), ('BYTE', 1), ('SH_UP', 1), ('FILL', 3),
            ('WR_RAM', 1), ('WR_ACC', 1), ('WR_ST', 1), ('LD_FLAGS', 1), ('Z_ZERO', 1),
            ('LD_LINK', 1), ('ST_SET', 8), ('ST_CLR', 8)]
DEC_TB = """`default_nettype none
module dec_dump;
    reg [15:0] I;
    wire VALID, IMM, TEST, BYTE, SH_UP, WR_RAM, WR_ACC, WR_ST, LD_FLAGS, Z_ZERO, LD_LINK;
    wire [3:0] SRC_R, SRC_S, SRC_U, ALU_OP;
    wire [2:0] FN, FILL;
    wire [1:0] CIN;
    wire [7:0] ST_SET, ST_CLR;
    am29116_decoder u (.I(I), .VALID(VALID), .IMM(IMM), .TEST(TEST), .BYTE(BYTE),
        .SRC_R(SRC_R), .SRC_S(SRC_S), .SRC_U(SRC_U), .FN(FN), .ALU_OP(ALU_OP), .CIN(CIN),
        .SH_UP(SH_UP), .FILL(FILL), .WR_RAM(WR_RAM), .WR_ACC(WR_ACC), .WR_ST(WR_ST),
        .LD_FLAGS(LD_FLAGS), .Z_ZERO(Z_ZERO), .LD_LINK(LD_LINK), .ST_SET(ST_SET),
        .ST_CLR(ST_CLR));
    integer k, f;
    initial begin
        f = $fopen("%s", "w");
        for (k = 0; k < 65536; k = k + 1) begin
            I = k; #1;
            $fwrite(f, "%%h %%h\\n", {CIN, ALU_OP, FN, SRC_U, SRC_S, SRC_R},
                    {ST_CLR, ST_SET, LD_LINK, Z_ZERO, LD_FLAGS, WR_ST, WR_ACC, WR_RAM,
                     FILL, SH_UP, BYTE, TEST, IMM, VALID});
        end
        $fclose(f);
        $finish;
    end
endmodule
"""


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def decoder_tables():
    """(table A, table B) from simulating rtl/am29116_decoder.v."""
    os.makedirs(BUILD, exist_ok=True)
    tb, vvp = os.path.join(BUILD, 'dec_dump.v'), os.path.join(BUILD, 'dec_dump.vvp')
    out = os.path.join(BUILD, 'dec_dump.txt')
    with open(tb, 'w') as fh:
        fh.write(DEC_TB % out)
    run(['iverilog', '-g2012', '-I', RTL, '-o', vvp, tb, os.path.join(RTL, 'am29116_decoder.v')])
    run(['vvp', '-n', vvp])
    a, b = [], []
    with open(out) as fh:
        for line in fh:
            x, y = line.split()
            a.append(int(x, 16))
            b.append(int(y, 16))
    assert len(a) == 65536
    return a, b


def fields(c, word, spec):
    w = sum(n for _, n in spec)
    lo, ranges = 0, []
    for _, n in spec:
        ranges.append((lo, lo + n - 1))
        lo += n
    for (name, n), part in zip(spec, c.bits(word, w, ranges)):
        c.add('Buffer', [('width', n)], out=name, **{'in': part})


def decoder(p):
    c = p.circuit('am29116_decoder', 'decoder')
    c.input('I', 16)
    for name, n in FIELDS_A + FIELDS_B:
        c.output(name, n)
    ta, tb = decoder_tables()
    c.rom('I', 'wa', 16, 21, ta, label='DEC_A')
    c.rom('I', 'wb', 16, 30, tb, label='DEC_B')
    fields(c, 'wa', FIELDS_A)
    fields(c, 'wb', FIELDS_B)
    return c


def instruction_latch(p):
    c = p.circuit('am29116_instruction_latch', 'instruction_latch')
    c.input('CP'), c.input('IEN_n'), c.input('I', 16), c.input('IMM')
    c.output('INSTR', 16), c.output('PHASE2')
    load = c.expr('~PHASE2 & IMM & ~IEN_n', out='load')
    c.add('Register', [('width', 16)], label='HELD', q='held', d='I', clk='CP', en=load)
    c.add('Register', [('width', 1)], label='PHASE2', q='PHASE2', d=load, clk='CP')
    c.mux('PHASE2', ['I', 'held'], out='INSTR', width=16)
    return c


def byte_regs(c, d, en, byte, n, sel=None):
    """n 16-bit words written as bytes: the low byte when en_k, the high
    byte too when not BYTE. Returns the word nets."""
    words = []
    dl, dh = c.bits(d, 16, [(0, 7), (8, 15)])
    hi_en = c.NOT(byte)
    for k in range(n):
        e = en if sel is None else c.AND(en, sel[k])
        lo, hi = c.tmp('lo'), c.tmp('hi')
        c.add('Register', [('width', 8)], label='L%d' % k, q=lo, d=dl, clk='CP', en=e)
        c.add('Register', [('width', 8)], label='H%d' % k, q=hi, d=dh, clk='CP',
              en=c.AND(e, hi_en))
        words.append((lo, hi))
    return words


def ram(p):
    c = p.circuit('am29116_ram', 'ram 32 x 16')
    c.input('CP'), c.input('WE'), c.input('BYTE'), c.input('ADDR', 5), c.input('Din', 16)
    c.output('Dout', 16)
    c.add('Decoder', [('select', 5)], sel='ADDR', **{'out%d' % k: 'w%d' % k for k in range(32)})
    words = byte_regs(c, 'Din', 'WE', 'BYTE', 32, ['w%d' % k for k in range(32)])
    lo = c.mux('ADDR', [w[0] for w in words], width=8, selw=5)
    hi = c.mux('ADDR', [w[1] for w in words], width=8, selw=5)
    c.join([lo, hi], [8, 8], out='Dout')
    return c


def acc(p):
    c = p.circuit('am29116_acc', 'acc')
    c.input('CP'), c.input('WE'), c.input('BYTE'), c.input('D', 16), c.output('Q', 16)
    (lo, hi), = byte_regs(c, 'D', 'WE', 'BYTE', 1)
    c.join([lo, hi], [8, 8], out='Q')
    return c


def barrel_shifter(p):
    c = p.circuit('am29116_barrel_shifter', 'barrel_shifter')
    c.input('D', 16), c.input('N', 4), c.input('BYTE'), c.output('Y', 16)
    c.add('Shifter', [('width', 16), ('shift', 'rl')], out='w', dist='N', **{'in': 'D'})
    dl, dh = c.bits('D', 16, [(0, 7), (8, 15)])
    n3 = c.bits('N', 4, [(0, 2)])[0]
    c.add('Shifter', [('width', 8), ('shift', 'rl')], out='b', dist=n3, **{'in': dl})
    c.mux('BYTE', ['w', c.join(['b', dh], [8, 8])], out='Y', width=16)
    return c


def priority_encoder(p):
    c = p.circuit('am29116_priority_encoder', 'priority_encoder')
    c.input('R', 16), c.input('MASK', 16), c.input('BYTE'), c.output('Y', 16)
    keep = c.mux('BYTE', [c.const(0xFFFF, 16), c.const(0x00FF, 16)], width=16)
    d = c.AND('R', c.NOT('MASK', width=16), keep, width=16)
    bits = c.split(d, 16)
    h = c.const(0, 4)
    for k in range(1, 16):                   # the highest set bit wins
        h = c.mux(bits[k], [h, c.const(k, 4)], width=4)
    top = c.mux('BYTE', [c.const(16, 5), c.const(8, 5)], width=5)
    code = c.tmp('code')
    c.add('Subtractor', [('width', 5)], a=top, b=c.join([h, c.const(0)], [4, 1]), out=code)
    code = c.mux(c.OR(*bits), [c.const(0, 5), code], width=5)
    c.join([code, c.const(0, 11)], [5, 11], out='Y')
    return c


def alu(p):
    c = p.circuit('am29116_alu', 'alu')
    c.input('OP', 4), c.input('BYTE'), c.input('CIN'), c.input('R', 16), c.input('S', 16)
    c.output('F', 16), c.output('C'), c.output('N'), c.output('OVR'), c.output('Z')
    nr, ns = c.NOT('R', width=16), c.NOT('S', width=16)
    op = c.bits('OP', 4, [(1, 3)])[0]                     # OP / 2: the operand pair
    a = c.mux(op, ['S', 'R', 'R', 'R', 'R', 'R', 'R', 'R'], out='A', width=16)
    b = c.mux(op, [nr, ns, 'S', 'S', 'S', 'S', 'S', 'S'], out='B', width=16)
    c.add('Adder', [('width', 16)], a=a, b=b, cin='CIN', out='SUM', cout='C16')
    c.add('Comparator', [('width', 4), ('mode', 'unsigned')], a='OP', b=c.const(6, 4),
          lt='ARITH')
    z = c.const(0, 16)
    c.mux('OP', ['SUM'] * 6 + [c.AND('R', 'S', width=16), c.NAND('R', 'S', width=16),
                               c.XOR('R', 'S', width=16), c.NOR('R', 'S', width=16),
                               c.OR('R', 'S', width=16), c.XNOR('R', 'S', width=16), 'R',
                               z, z, z], out='F', width=16)
    s7, s8, s15 = c.bits('SUM', 16, [(7, 7), (8, 8), (15, 15)])
    a7, a8, a15 = c.bits(a, 16, [(7, 7), (8, 8), (15, 15)])
    b7, b8, b15 = c.bits(b, 16, [(7, 7), (8, 8), (15, 15)])
    cout = c.mux('BYTE', ['C16', c.XOR(s8, a8, b8)], out='COUT')
    cmsb = c.mux('BYTE', [c.XOR(s15, a15, b15), c.XOR(s7, a7, b7)], out='CMSB')
    c.AND('ARITH', cout, out='C')
    c.AND('ARITH', c.XOR(cout, cmsb), out='OVR')
    f7, f15 = c.bits('F', 16, [(7, 7), (15, 15)])
    c.mux('BYTE', [f15, f7], out='N')
    fl, fh = c.bits('F', 16, [(0, 7), (8, 15)])
    zl = c.NOR(*c.split(fl, 8))
    c.mux('BYTE', [c.AND(zl, c.NOR(*c.split(fh, 8))), zl], out='Z')
    return c


def status_register(p):
    c = p.circuit('am29116_status_register', 'status_register')
    for n in ('CP', 'EN', 'BYTE', 'LD_FLAGS', 'Z_IN', 'C_IN', 'N_IN', 'OVR_IN', 'LD_LINK',
              'LINK_IN'):
        c.input(n)
    c.input('SET', 8), c.input('CLR', 8), c.input('LD_Y'), c.input('Y', 8), c.output('Q', 8)
    q30, q4, q75 = c.bits('Q', 8, [(0, 3), (4, 4), (5, 7)])
    n30 = c.mux('LD_FLAGS', [q30, c.join(['Z_IN', 'C_IN', 'N_IN', 'OVR_IN'], [1] * 4)],
                width=4)
    n4 = c.mux('LD_LINK', [q4, 'LINK_IN'])
    nxt = c.AND(c.OR(c.join([n30, n4, q75], [4, 1, 3]), 'SET', width=8),
                c.NOT('CLR', width=8), width=8)
    nl, nh = c.bits(nxt, 8, [(0, 3), (4, 7)])
    yl, yh = c.bits('Y', 8, [(0, 3), (4, 7)])
    lo = c.mux('LD_Y', [nl, yl], width=4)
    hi = c.mux(c.expr('LD_Y & ~BYTE'), [nh, yh], width=4)
    c.add('Register', [('width', 8)], label='ST', q='Q', d=c.join([lo, hi], [4, 4]), clk='CP',
          en='EN')
    return c


def test_logic(p):
    c = p.circuit('am29116_test_logic', 'test_logic')
    c.input('STATUS', 8), c.input('USE_I'), c.input('I_SEL', 4), c.input('T_SEL', 4)
    c.output('CT')
    z, cy, n, ovr, link, f1, f2, f3 = c.split('STATUS', 8)
    nxv = c.XOR(n, ovr)
    zero = c.const(0)
    sel = c.mux('USE_I', ['T_SEL', 'I_SEL'], width=4)
    c.mux(sel, [c.OR(nxv, z), nxv, z, ovr, zero, cy, c.OR(z, c.NOT(cy)), n, link, f1, f2, f3,
                zero, zero, zero, zero], out='CT')
    return c


SRC = ['RAM', 'ACC', 'D', 'I', 'ZERO', 'D0E', 'DSE', 'P2N', 'NP2N', 'STATUS', 'ONES']


def core(p):
    c = p.circuit('am29116_core', 'core')
    c.input('I', 16), c.input('IEN_n'), c.input('SRE_n'), c.input('OEt'), c.input('CP')
    c.input('Tin', 4), c.input('DLATCH', 16)
    c.output('Tout', 4), c.output('YBUS', 16), c.output('CT')
    c.sub(instruction_latch(p), CP='CP', IEN_n='IEN_n', I='I', IMM='d_imm', INSTR='instr',
          PHASE2='phase2')
    c.sub(decoder(p), I='instr', VALID='d_valid', IMM='d_imm', TEST='d_test', BYTE='d_byte',
          SRC_R='d_src_r', SRC_S='d_src_s', SRC_U='d_src_u', FN='d_fn', ALU_OP='d_alu_op',
          CIN='d_cin', SH_UP='d_sh_up', FILL='d_fill', WR_RAM='d_wr_ram', WR_ACC='d_wr_acc',
          WR_ST='d_wr_st', LD_FLAGS='d_ld_flags', Z_ZERO='d_z_zero', LD_LINK='d_ld_link',
          ST_SET='d_st_set', ST_CLR='d_st_clr')
    c.expr('d_valid & ~IEN_n & ~(d_imm & ~phase2)', out='commit')
    addr, n = c.bits('instr', 16, [(0, 4), (9, 12)])
    c.sub(ram(p), CP='CP', WE=c.AND('commit', 'd_wr_ram'), BYTE='d_byte', ADDR=addr, Din='y',
          Dout='ram_q')
    c.sub(acc(p), CP='CP', WE=c.AND('commit', 'd_wr_acc'), BYTE='d_byte', D='y', Q='acc_q')
    c.rom(n, 'p2n', 4, 16, [1 << k for k in range(16)], label='P2N')
    dl, d7 = c.bits('DLATCH', 16, [(0, 7), (7, 7)])
    src = {'RAM': 'ram_q', 'ACC': 'acc_q', 'D': 'DLATCH', 'I': 'I', 'ZERO': c.const(0, 16),
           'D0E': c.join([dl, c.const(0, 8)], [8, 8]), 'DSE': c.join([dl] + [d7] * 8,
                                                                     [8] + [1] * 8),
           'P2N': 'p2n', 'NP2N': c.NOT('p2n', width=16),
           'STATUS': c.join(['st', c.const(0, 8)], [8, 8]), 'ONES': c.const(0xFFFF, 16)}
    nets = [src[k] for k in SRC] + [src['ZERO']] * 5
    for v, s in (('r', 'd_src_r'), ('s', 'd_src_s'), ('u', 'd_src_u')):
        c.mux(s, nets, out=v, width=16)
    c.sub(barrel_shifter(p), D='u', N=n, BYTE='d_byte', Y='rot_u')
    c.sub(priority_encoder(p), R='r', MASK='s', BYTE='d_byte', Y='prio')
    sc, sn, sovr, slink = c.bits('st', 8, [(k, k) for k in range(1, 5)])
    zero = c.const(0)
    fill = c.mux('d_fill', [zero, c.const(1), slink, sc, c.XOR(sn, sovr), zero, zero, zero],
                 out='fill')
    u0, u7, u15, u14_0, u15_1, u6_0, u7_1 = c.bits(
        'u', 16, [(0, 0), (7, 7), (15, 15), (0, 14), (1, 15), (0, 6), (1, 7)])
    w_up = c.join([fill, u14_0], [1, 15])
    w_dn = c.join([u15_1, fill], [15, 1])
    b_up = c.join([fill, u6_0, u7, u6_0], [1, 7, 1, 7])
    b_dn = c.join([u7_1, fill, u7_1, fill], [7, 1, 7, 1])
    shifted = c.mux(c.join(['d_sh_up', 'd_byte'], [1, 1]), [w_dn, w_up, b_dn, b_up],
                    out='shifted', width=16)
    sh_link = c.mux(c.join(['d_sh_up', 'd_byte'], [1, 1]), [u0, u15, u0, u7], out='sh_link')
    r0, r15, r14_0, r15_1 = c.bits('r', 16, [(0, 0), (15, 15), (0, 14), (1, 15)])
    crcf = c.XOR(c.join([zero, r14_0], [1, 15]),
                 c.AND('s', c.join([c.XOR(slink, r15)] * 16, [1] * 16), width=16), width=16)
    crcr = c.XOR(c.join([r15_1, zero], [15, 1]),
                 c.AND('s', c.join([c.XOR(slink, r0)] * 16, [1] * 16), width=16), width=16)
    ns = c.NOT('s', width=16)
    merge = c.OR(c.AND('r', ns, width=16), c.AND('rot_u', 's', width=16), width=16)
    comp = c.AND(c.XOR('r', 'rot_u', width=16), ns, width=16)
    c.mux('d_fn', ['r', shifted, 'rot_u', merge, comp, 'prio', crcf, crcr], out='fn_out',
          width=16)
    c.mux('d_fn', [sh_link] * 6 + [r15, r0], out='link_in')
    c.add('Comparator', [('width', 3), ('mode', 'unsigned')], a='d_fn', b=c.const(0, 3),
          eq='use_alu')
    cin = c.mux('d_cin', [zero, c.const(1), sc, zero])
    c.sub(alu(p), OP=c.mux('use_alu', [c.const(12, 4), 'd_alu_op'], width=4), BYTE='d_byte',
          CIN=cin, R=c.mux('use_alu', ['fn_out', 'r'], width=16), S='s', F='y', C='f_c',
          N='f_n', OVR='f_ovr', Z='f_z')
    c.sub(status_register(p), CP='CP', EN=c.expr('commit & ~SRE_n'), BYTE='d_byte',
          LD_FLAGS='d_ld_flags', Z_IN=c.expr('f_z & ~d_z_zero'), C_IN='f_c', N_IN='f_n',
          OVR_IN='f_ovr', LD_LINK='d_ld_link', LINK_IN='link_in', SET='d_st_set',
          CLR='d_st_clr', LD_Y='d_wr_st', Y=c.bits('y', 16, [(0, 7)])[0], Q='st')
    c.add('Buffer', [('width', 16)], out='YBUS', **{'in': 'y'})
    st30 = c.bits('st', 8, [(0, 3)])[0]
    c.add('Buffer', [('width', 4)], out='Tout', **{'in': st30})
    c.sub(test_logic(p), STATUS='st', USE_I=c.expr('d_test & ~IEN_n & ~phase2'),
          I_SEL=c.bits('instr', 16, [(1, 4)])[0], T_SEL=c.mux('OEt', ['Tin', st30], width=4),
          CT='CT')
    return c


def dle(p):
    c = p.circuit('am29116_dle', 'dle')
    c.input('CP'), c.input('DLE'), c.input('D', 16), c.input('OWN'), c.input('D_OWN', 16)
    c.output('Q', 16)
    c.add('Register', [('width', 16)], label='HELD', q='held', clk='CP', en='DLE',
          d=c.mux('OWN', ['D', 'D_OWN'], width=16))
    c.mux(c.expr('DLE & ~OWN'), ['held', 'D'], out='Q', width=16)
    return c


PINS_IN = [('I', 16), ('IEN_n', 1), ('SRE_n', 1), ('DLE', 1), ('OEy_n', 1), ('OEt', 1),
           ('CP', 1), ('Tin', 4), ('Yin', 16)]
PINS_OUT = [('Tout', 4), ('Yout', 16), ('CT', 1)]


def build():
    p = circ.Project('am29116')
    t = p.circuit('am29116', 'Am29116')
    for n, w in PINS_IN:
        t.input(n, w)
    for n, w in PINS_OUT:
        t.output(n, w)
    t.sub(core(p), I='I', IEN_n='IEN_n', SRE_n='SRE_n', OEt='OEt', CP='CP', Tin='Tin',
          DLATCH='d_q', Tout='Tout', YBUS='Yout', CT='CT')
    t.sub(dle(p), CP='CP', DLE='DLE', D='Yin', OWN=t.NOT('OEy_n'), D_OWN='Yout', Q='d_q')
    return p


def stimulus(cycles, seed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        model.gen(cycles, seed)
    return [ln for ln in buf.getvalue().split('\n') if ln.strip()]


def rtl_y(lines):
    """Yout of the RTL (tb/tb_am29116.v) for each stimulus line."""
    stim, trace = os.path.join(BUILD, 'logisim_stim.txt'), os.path.join(BUILD, 'logisim_trace.txt')
    with open(stim, 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
    run(['make', '-s', '-C', ROOT, 'build/tb_am29116.vvp'])
    run(['vvp', '-n', os.path.join(BUILD, 'tb_am29116.vvp'), '+stim=' + stim,
         '+trace=' + trace])
    with open(trace) as fh:
        return [int(ln.split()[0], 16) for ln in fh if ln.strip()]


def vectors(cycles=4000, seed=1):
    lines = stimulus(cycles, seed)
    ys = rtl_y(lines)
    m = model.Am29116()
    v = circ.Vectors(PINS_IN + PINS_OUT, seq=True)
    names = ('I', 'IEN_n', 'SRE_n', 'DLE', 'OEy_n', 'OEt', 'Yin', 'Tin')
    for line, ry in zip(lines, ys):
        vals = [int(x, 16) for x in line.split()]
        y, ct, tout = m.step(*vals, actual_y=ry)
        ins = dict(zip(names, vals))
        v.row(dict(ins, CP=0, Yout=ry if y is None else y, CT=ct, Tout=tout))
        v.row(dict(ins, CP=1))
    return v


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 4000
    seed = int(args[1]) if len(args) > 1 else 1
    sys.exit(circ.main(build, os.path.join(ROOT, 'logisim', 'am29116.circ'),
                       os.path.join(BUILD, 'logisim_vectors.txt'),
                       vectors=lambda: vectors(cycles, seed)))
