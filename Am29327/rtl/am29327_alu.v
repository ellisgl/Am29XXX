// Am29C327 floating-point and integer ALU (Figures 1-3). Operation stage
// (unpack, sign change, multiply, add, compare, integer unit), then the
// renormalize/round stage. Pipeline modes (M20, M19):
//   flow-through: both stages in one cycle;
//   single-pipelined: a register before renormalizing (register BC); a
//     multiply-accumulate instead stops after its multiply (register AB) and
//     adds T, selected in the next cycle, then rounds;
//   double-pipelined: multiply-accumulate uses AB and BC, other operations BC.
// The instruction travels with its operation; a pipelined multiply-accumulate
// in AB takes the adder, and the T multiplexer, from the next instruction.
module am29327_alu (
    input  wire         CLK,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [20:0]  mode,         // M10, M14-M18 are used elsewhere
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [13:0]  I,            // instruction register
    input  wire [2:0]   RM,
    input  wire         SDF,
    input  wire [3:0]   TSEL,
    input  wire [63:0]  P, Q, T,      // operand multiplexers
    input  wire         pdbl, qdbl, tdbl,
    output wire [3:0]   tsel_e,       // T multiplexer select in effect
    output wire         tint_e,       // ... and its constant type
    output wire [63:0]  Y,
    output wire [6:0]   Yfl,
    output wire         Ysdf
);
    wire [1:0] fmt = mode[1:0], alt = mode[3:2];
    wire       M4 = mode[4], M5 = mode[5], M6 = mode[6], M7 = mode[7], M8 = mode[8], M9 = mode[9];
    wire       M11 = mode[11], M12 = mode[12], M13 = mode[13], M19 = mode[19], M20 = mode[20];

    // ---- operand unpacking and the multiplier (current instruction) ----
    wire [2:0]         lpc, lqc;
    wire               lps, lqs, lpsn, lqsn;
    wire signed [13:0] lpe, lqe, lqtx;
    /* verilator lint_off UNUSEDSIGNAL */
    wire signed [13:0] lptx, ttx;          // true exponents of P and T: not needed
    wire [6:0]         lqib;               // IBM exponent of Q: not needed
    /* verilator lint_on UNUSEDSIGNAL */
    wire [55:0]        lpm, lqm;
    wire [51:0]        lpnf, lqnf;
    wire [6:0]         lpib;
    wire [63:0]        lpow, lqow;
    am29327_unpack u_unpack_p (.w(P), .dbl(pdbl), .fmt(fmt), .cls(lpc), .sign(lps), .E(lpe), .M(lpm),
                               .snan(lpsn), .nanf(lpnf), .texp(lptx), .ibme(lpib), .ow(lpow));
    am29327_unpack u_unpack_q (.w(Q), .dbl(qdbl), .fmt(fmt), .cls(lqc), .sign(lqs), .E(lqe), .M(lqm),
                               .snan(lqsn), .nanf(lqnf), .texp(lqtx), .ibme(lqib), .ow(lqow));

    // integer operand values, sign-extended from their own precision
    wire [63:0] pv = pdbl ? P : {{32{P[63]}}, P[63:32]};
    wire [63:0] qv = qdbl ? Q : {{32{Q[63]}}, Q[63:32]};
    wire [63:0] tv = tdbl ? T : {{32{T[63]}}, T[63:32]};
    wire        idbl = !SDF;
    wire        pneg = M11 & (idbl ? pv[63] : pv[31]);
    wire        qneg = M11 & (idbl ? qv[63] : qv[31]);
    wire [63:0] pmag = idbl ? (pneg ? -pv : pv) : {32'd0, pneg ? -pv[31:0] : pv[31:0]};
    wire [63:0] qmag = idbl ? (qneg ? -qv : qv) : {32'd0, qneg ? -qv[31:0] : qv[31:0]};
    wire [127:0] lprod;
    am29327_multiplier u_multiplier (.a(I[5] ? pmag : {8'd0, lpm}), .b(I[5] ? qmag : {8'd0, lqm}), .p(lprod));

    // ---- pipeline register AB: a multiply-accumulate after its multiply ----
    reg          abv;
    reg  [21:0]  ab_ins;                          // I, RM, SDF, TSEL
    reg  [198:0] ab_p;                            // cls sign E M snan nanf ibme ow dbl
    reg  [205:0] ab_q;                            // cls sign E M snan nanf texp ow dbl
    reg  [111:0] ab_prod;
    always @(posedge CLK) begin
        abv     <= M20 && (I[5:0] == 6'b001000);
        ab_ins  <= {I, RM, SDF, TSEL};
        ab_p    <= {lpc, lps, lpe, lpm, lpsn, lpnf, lpib, lpow, pdbl};
        ab_q    <= {lqc, lqs, lqe, lqm, lqsn, lqnf, lqtx, lqow, qdbl};
        ab_prod <= lprod[111:0];
    end
    wire ab_on = abv && M20;

    // ---- the instruction in the operation stage ----
    wire [13:0] eI    = ab_on ? ab_ins[21:8] : I;
    wire [2:0]  eRM   = ab_on ? ab_ins[7:5] : RM;
    wire        eSDF  = ab_on ? ab_ins[4] : SDF;
    assign tsel_e = ab_on ? ab_ins[3:0] : TSEL;
    assign tint_e = eI[5];

    wire [2:0]         pc = ab_on ? ab_p[198:196] : lpc;
    wire               ps = ab_on ? ab_p[195] : lps;
    wire signed [13:0] pe = ab_on ? $signed(ab_p[194:181]) : lpe;
    wire [55:0]        pm = ab_on ? ab_p[180:125] : lpm;
    wire               psn = ab_on ? ab_p[124] : lpsn;
    wire [51:0]        pnf = ab_on ? ab_p[123:72] : lpnf;
    wire [6:0]         pib = ab_on ? ab_p[71:65] : lpib;
    wire [63:0]        pow = ab_on ? ab_p[64:1] : lpow;
    wire               pd  = ab_on ? ab_p[0] : pdbl;
    wire [2:0]         qc = ab_on ? ab_q[205:203] : lqc;
    wire               qs = ab_on ? ab_q[202] : lqs;
    wire signed [13:0] qe = ab_on ? $signed(ab_q[201:188]) : lqe;
    wire [55:0]        qm = ab_on ? ab_q[187:132] : lqm;
    wire               qsn = ab_on ? ab_q[131] : lqsn;
    wire [51:0]        qnf = ab_on ? ab_q[130:79] : lqnf;
    wire signed [13:0] qtx = ab_on ? $signed(ab_q[78:65]) : lqtx;
    wire [63:0]        qow = ab_on ? ab_q[64:1] : lqow;
    wire               qd  = ab_on ? ab_q[0] : qdbl;
    wire [111:0]       prod = ab_on ? ab_prod : lprod[111:0];

    // T, in the source format of the operation
    wire [2:0]         tc;
    wire               ts, tsn;
    wire signed [13:0] te;
    wire [55:0]        tm;
    wire [51:0]        tnf;
    wire [6:0]         tib;
    wire [63:0]        tow;
    wire [1:0]         tfmt = (!eI[5] && eI[4:0] == 5'd12) ? alt : fmt;
    am29327_unpack u_unpack_t (.w(T), .dbl(tdbl), .fmt(tfmt), .cls(tc), .sign(ts), .E(te), .M(tm),
                               .snan(tsn), .nanf(tnf), .texp(ttx), .ibme(tib), .ow(tow));

    wire [63:0] iw;
    wire [6:0]  ifl;
    am29327_int_unit u_int_unit (.I(I), .rm(RM), .dbl(idbl), .M11(M11), .M12(M12), .M13(M13),
                                 .P(pv), .Q(qv), .T(tv), .prod(lprod), .pneg(pneg ^ qneg), .w(iw), .fl(ifl));

    wire               o_fin, o_spec, o_vs, o_vz, o_vzs, o_vze_ok, o_fx, o_fv, o_fr, o_fi, o_W;
    wire [63:0]        o_fw, o_sw;
    wire [6:0]         o_ffl, o_vze;
    wire signed [13:0] o_vE;
    wire [127:0]       o_vF;
    wire [3:0]         o_cmp;
    wire [1:0]         o_rfmt;
    am29327_operation u_operation (
        .I(eI), .rm(eRM), .sdf(eSDF), .fmt(fmt), .alt(alt), .M4(M4), .M5(M5),
        .pc(pc), .qc(qc), .tc(tc), .ps(ps), .qs(qs), .ts(ts), .pe(pe), .qe(qe), .te(te),
        .pm(pm), .qm(qm), .tm(tm), .psn(psn), .qsn(qsn), .tsn(tsn), .pnf(pnf), .qnf(qnf), .tnf(tnf),
        .qtexp(qtx), .pibme(pib), .tibme(tib), .pow(pow), .qow(qow), .tow(tow),
        .pdbl(pd), .qdbl(qd), .tdbl(tdbl), .prod(prod), .iw(iw), .ifl(ifl),
        .fin(o_fin), .fw(o_fw), .ffl(o_ffl), .spec(o_spec), .sw(o_sw),
        .vs(o_vs), .vE(o_vE), .vF(o_vF), .vz(o_vz), .vzs(o_vzs), .vze(o_vze), .vze_ok(o_vze_ok),
        .fx(o_fx), .fv(o_fv), .fr(o_fr), .fi(o_fi), .cmp(o_cmp), .W(o_W), .rfmt(o_rfmt));

    // ---- pipeline register BC: an operation result before rounding ----
    localparam BW = 317;
    wire [BW-1:0] path = {o_fin, o_fw, o_ffl, o_spec, o_sw, o_vs, o_vE, o_vF, o_vz, o_vzs, o_vze, o_vze_ok,
                          o_fx, o_fv, o_fr, o_fi, o_cmp, o_W, o_rfmt, eI[4:0], eI[5], !eSDF, eRM,
                          eI[7:6], eI[11:10], ps, ts};
    reg  [BW-1:0] bc;
    always @(posedge CLK)
        bc <= path;
    wire [BW-1:0] c = (!M20 || (!M19 && ab_on)) ? path : bc;

    wire               c_fin = c[316];
    wire [63:0]        c_fw  = c[315:252];
    wire [6:0]         c_ffl = c[251:245];
    wire               c_spec = c[244];
    wire [63:0]        c_sw  = c[243:180];
    wire               c_vs  = c[179];
    wire signed [13:0] c_vE  = $signed(c[178:165]);
    wire [127:0]       c_vF  = c[164:37];
    wire               c_vz = c[36], c_vzs = c[35];
    wire [6:0]         c_vze = c[34:28];
    wire               c_vze_ok = c[27];
    wire               c_fx = c[26], c_fv = c[25], c_fr = c[24], c_fi = c[23];
    wire [3:0]         c_cmp = c[22:19];
    wire               c_W = c[18];
    wire [1:0]         c_rfmt = c[17:16];
    wire [4:0]         c_op = c[15:11];
    wire               c_int = c[10], c_dbl = c[9];
    wire [2:0]         c_rm = c[8:6];
    wire [1:0]         c_sf = c[5:4], c_sq = c[3:2];
    wire               c_sgnP = c[1], c_sgnT = c[0];

    // ---- renormalize / round, sign change, flags ----
    wire [63:0] pr;
    wire        pfx, pfu, pfv, pfr;
    am29327_renormalize u_renormalize (
        .s(c_vs), .E(c_vE), .F(c_vF), .z(c_vz), .zs(c_vzs), .ze(c_vze), .ze_ok(c_vze_ok),
        .fmt(c_rfmt), .dbl(c_dbl), .rm(c_rm), .M4(M4), .M6(M6), .M7(M7), .M8(M8), .M9(M9),
        .r(pr), .fx(pfx), .fu(pfu), .fv(pfv), .fr(pfr));
    am29327_result u_result (
        .fin(c_fin), .fw(c_fw), .ffl(c_ffl), .spec(c_spec), .sw(c_sw), .pr(pr),
        .pfx(pfx), .pfu(pfu), .pfv(pfv), .pfr(pfr), .fx(c_fx), .fv(c_fv), .fr(c_fr), .fi(c_fi),
        .cmp(c_cmp), .W(c_W), .op(c_op), .isint(c_int), .fmt(fmt), .rfmt(c_rfmt), .dbl(c_dbl),
        .sf(c_sf), .sq(c_sq), .sgnP(c_sgnP), .sgnT(c_sgnT), .Y(Y), .fl(Yfl));
    assign Ysdf = !c_dbl;
endmodule
