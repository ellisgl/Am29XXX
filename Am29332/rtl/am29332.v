`default_nettype none
// Am29332 32-bit ALU (AMD 1988 data book, Figure 1; 1987 Instruction Manual).
// Bidirectional pins are split into _in/_out/_oe. In slave mode (SLAVE HIGH)
// nothing is driven and MSERR compares the chip's values with the pins.
// FLAGS is {L, V, N, Z, C}.
module am29332 (
    input  wire        CP,
    input  wire [8:0]  I,
    input  wire [31:0] DA,
    input  wire [31:0] DB,
    input  wire [3:0]  PA,
    input  wire [3:0]  PB,
    input  wire [5:0]  P,
    input  wire [4:0]  W,
    input  wire        BOROW,
    input  wire        MCIN,
    input  wire        MLINK,
    input  wire        MM,         // M/m: HIGH takes MCin and MLINK
    input  wire        RS,
    input  wire        HOLD,
    input  wire        OEY_n,
    input  wire        SLAVE,
    output wire [31:0] Y_out,
    input  wire [31:0] Y_in,
    output wire        Y_oe,
    output wire [3:0]  PY_out,
    input  wire [3:0]  PY_in,
    output wire [4:0]  FLAGS_out,
    input  wire [4:0]  FLAGS_in,
    output wire        FLAGS_oe,
    output wire        PERR_out,
    input  wire        PERR_in,
    output wire        PERR_oe,
    output wire        MSERR
);
    wire [6:0]  op;
    wire [1:0]  bwc;
    wire [31:0] bm;
    wire [4:0]  msb;
    wire        p_reg, w_reg;
    am29332_instr_decode u_dec (.I(I), .OP(op), .BWC(bwc), .BM(bm), .MSB(msb),
                                .P_REG(p_reg), .W_REG(w_reg));

    wire        perr;
    am29332_parity_checker u_pchk (.DA(DA), .PA(PA), .DB(DB), .PB(PB), .PERR(perr));

    wire [31:0] st, str, q;
    wire        cin, lin;
    am29332_macro_mux u_mm (.MM(MM), .MCIN(MCIN), .MLINK(MLINK), .C(st[16]), .L(st[20]),
                            .CIN(cin), .LIN(lin));

    wire [4:0]  width;
    wire [5:0]  pos;
    am29332_width_mux u_wmux (.SEL_REG(w_reg), .W(W), .WR(st[12:8]), .WIDTH(width));
    am29332_pos_mux   u_pmux (.SEL_REG(p_reg), .P(P), .PR(st[5:0]), .POS(pos));

    wire [31:0] fm, fm0, fun;
    am29332_mask_generator u_mask (.POS(pos[4:0]), .WIDTH(width), .FM(fm), .FM0(fm0));
    am29332_funnel_shifter u_fun (.OP(op), .A(DA), .B(DB), .POS(pos), .F(fun));

    wire [33:0] r;
    wire [1:0]  ym, nm, qf, stb;
    wire        yf, yfull, fc, fv, fl, fmf, fs, zm, zv, nv, nce, pre, ldst;
    wire [2:0]  us, qm;
    wire [6:0]  fe;
    wire [31:0] zsel;
    wire [7:0]  ncv;
    wire [4:0]  prv;
    am29332_alu u_alu (.OP(op), .BWC(bwc), .BM(bm), .MSB(msb), .A(DA), .B(DB), .Q(q), .STR(str),
                       .CIN(cin), .LIN(lin), .BOROW(BOROW), .POS(pos), .FUN(fun), .FM(fm), .FM0(fm0),
                       .R(r), .YM(ym), .YF(yf), .YFULL(yfull), .US(us), .QM(qm), .QF(qf), .FE(fe),
                       .FC(fc), .FV(fv), .FL(fl), .FMF(fmf), .FS(fs), .ZM(zm), .ZV(zv), .ZSEL(zsel),
                       .NM(nm), .NV(nv), .NCE(nce), .NCV(ncv), .PRE(pre), .PRV(prv), .LDST(ldst),
                       .STB(stb));

    wire [31:0] y_sh;
    am29332_updown_shifter u_sh (.R(r), .YM(ym), .YF(yf), .YFULL(yfull), .US(us), .BM(bm), .MSB(msb),
                                 .A(DA), .B(DB), .Q(q), .STR(str), .Y(y_sh));

    wire [31:0] sn;
    am29332_status_next u_snext (.ST(st), .Y(y_sh), .R(r[31:0]), .BM(bm), .MSB(msb), .LDST(ldst),
                                 .PRE(pre), .PRV(prv), .STB(stb), .BITPOS(pos[4:0]), .FE(fe),
                                 .FC(fc), .FV(fv), .FL(fl), .FMF(fmf), .FS(fs), .ZM(zm), .ZV(zv),
                                 .ZSEL(zsel), .NM(nm), .NV(nv), .NCE(nce), .NCV(ncv), .SN(sn));
    am29332_status_register u_st (.CP(CP), .HOLD(HOLD), .BOROW(BOROW), .D(sn), .ST(st), .STR(str));

    // SETBIT-/RSTBIT-STAT put the new status (as read) on Y
    wire [31:0] snr = {sn[31:24], 1'b0, sn[22:16],
                       ((sn[17] ^ sn[18]) | sn[19]), (sn[17] ^ sn[18]),
                       ((BOROW ? sn[16] : !sn[16]) | sn[19]), sn[12:0]};
    wire [31:0] y = (stb != 2'd0) ? snr : y_sh;

    wire [31:0] qn;
    am29332_q_shifter  u_qsh (.QM(qm), .QF(qf), .R(r[31:0]), .Q(q), .BM(bm), .MSB(msb), .QN(qn));
    am29332_q_register u_q   (.CP(CP), .HOLD(HOLD), .D(qn), .Q(q));

    wire [4:0] flags;
    am29332_status_mux u_smux (.RS(RS), .HOLD(HOLD), .FE(fe[4:0]), .ST(st[20:16]), .SN(sn[20:16]), .FLAGS(flags));

    wire [3:0] py;
    am29332_parity_gen u_pgen (.Y(y), .PY(py));

    assign Y_out     = y;
    assign PY_out    = py;
    assign Y_oe      = !OEY_n && !SLAVE;
    assign FLAGS_out = flags;
    assign FLAGS_oe  = !SLAVE;
    assign PERR_out  = perr;
    assign PERR_oe   = !SLAVE;

    am29332_ms_comparator u_cmp (.OEY_n(OEY_n), .Y_pre(y), .Y_pin(Y_in), .PY_pre(py), .PY_pin(PY_in),
                                 .ST_pre(flags), .ST_pin(FLAGS_in), .PERR_pre(perr), .PERR_pin(PERR_in),
                                 .MSERR(MSERR));
endmodule
