`default_nettype none
// Am29323 / Am29C323 32-bit parallel multiplier with 67-bit accumulator
// (AMD Am29300 handbook 1985; Am29C323 databook 1988).
//
// The submodules are the blocks of the detailed block diagram (BD003049):
// parity checkers on X and Y, the XA/XB and YA/YB registers and their
// multiplexers, the instruction register, the 32 x 32 multiplier array, the
// 32-bit shifter, the 67-bit adder, the product register, the temporary
// register and its multiplexer, the output multiplexer, the parity
// generator and the hard error detector.
//
// Everything is clocked on the rising edge of CLK, each register with its
// own active-LOW enable. FTX, FTY and FTI make the input and instruction
// registers transparent; FTP routes the adder straight to the output
// multiplexer. The product and temporary registers cannot be bypassed.
//
// P, PP and PRERR are bidirectional, split into _in (the pin), _out and _oe.
// In slave mode (SLAVE HIGH) all three are inputs and HDERR reports any
// difference from this chip's own results.
module am29323 (
    input  wire        CLK,
    input  wire [31:0] X,
    input  wire [31:0] Y,
    input  wire [3:0]  PX,
    input  wire [3:0]  PY,
    input  wire        ENXA_n,
    input  wire        ENXB_n,
    input  wire        ENYA_n,
    input  wire        ENYB_n,
    input  wire        ENI_n,
    input  wire        ENP_n,
    input  wire        ENT_n,
    input  wire        XSEL,
    input  wire        YSEL,
    input  wire        TCX,
    input  wire        TCY,
    input  wire        ACC0,
    input  wire        ACC1,
    input  wire        RND,
    input  wire        FTX,
    input  wire        FTY,
    input  wire        FTI,
    input  wire        FTP,
    input  wire        FA,
    input  wire        TSEL,
    input  wire        PSEL0,
    input  wire        PSEL1,
    input  wire        OE_n,
    input  wire        SLAVE,
    input  wire [31:0] P_in,
    output wire [31:0] P_out,
    output wire        P_oe,
    input  wire [3:0]  PP_in,
    output wire [3:0]  PP_out,
    output wire        PP_oe,
    input  wire        PRERR_in,
    output wire        PRERR_out,
    output wire        PRERR_oe,
    output wire        HDERR
);
    wire [31:0] xa, xb, ya, yb, xm, ym, t, t_in, pmux;
    wire [6:0]  ir;
    wire [63:0] prod;
    wire [66:0] fb, sum, pr;
    wire [3:0]  ppg;
    wire        xerr, yerr, pen;

    // ------------------------------------------------------------ inputs
    am29323_parity_check u_xpc (.D(X), .P(PX), .ERR(xerr));
    am29323_parity_check u_ypc (.D(Y), .P(PY), .ERR(yerr));

    am29323_register #(32) u_xa (.CLK(CLK), .EN_n(ENXA_n), .D(X), .Q(xa));
    am29323_register #(32) u_xb (.CLK(CLK), .EN_n(ENXB_n), .D(X), .Q(xb));
    am29323_register #(32) u_ya (.CLK(CLK), .EN_n(ENYA_n), .D(Y), .Q(ya));
    am29323_register #(32) u_yb (.CLK(CLK), .EN_n(ENYB_n), .D(Y), .Q(yb));

    am29323_instruction_register u_ir (.CLK(CLK), .ENI_n(ENI_n), .FTI(FTI),
                                       .D({RND, ACC1, ACC0, TCY, TCX, YSEL, XSEL}), .Q(ir));
    wire i_xsel = ir[0], i_ysel = ir[1], i_tcx = ir[2], i_tcy = ir[3];
    wire i_acc0 = ir[4], i_acc1 = ir[5], i_rnd = ir[6];

    am29323_input_mux u_xmux (.FT(FTX), .SEL(i_xsel), .BUS(X), .A(xa), .B(xb), .Q(xm));
    am29323_input_mux u_ymux (.FT(FTY), .SEL(i_ysel), .BUS(Y), .A(ya), .B(yb), .Q(ym));

    // ------------------------------------------------------------ arithmetic
    am29323_multiplier_array u_mul (.X(xm), .Y(ym), .TCX(i_tcx), .TCY(i_tcy), .P(prod));
    am29323_shifter u_sh (.ACC0(i_acc0), .ACC1(i_acc1), .PR(pr), .Q(fb));
    am29323_adder u_add (.A(fb), .PROD(prod), .SIGNED(i_tcx | i_tcy), .RND(i_rnd), .S(sum));
    am29323_register #(67) u_pr (.CLK(CLK), .EN_n(ENP_n), .D(sum), .Q(pr));

    // ------------------------------------------------------------ outputs
    am29323_t_mux u_tmux (.TSEL(TSEL), .FA(FA), .PR(pr), .Q(t_in));
    am29323_register #(32) u_t (.CLK(CLK), .EN_n(ENT_n), .D(t_in), .Q(t));

    am29323_output_mux u_omux (.PSEL({PSEL1, PSEL0}), .FA(FA), .FTP(FTP), .T(t), .PR(pr),
                               .SUM(sum), .Q(pmux), .EN(pen));
    am29323_parity_gen u_pg (.D(pmux), .PP(ppg));

    wire prerr = xerr | yerr;
    wire p_en  = pen & !OE_n;

    am29323_hard_error u_hd (.CMP_P(p_en), .P_int(pmux), .P_pin(P_in), .PP_int(ppg),
                             .PP_pin(PP_in), .PRERR_int(prerr), .PRERR_pin(PRERR_in),
                             .HDERR(HDERR));

    assign P_out     = pmux;
    assign P_oe      = p_en & !SLAVE;
    assign PP_out    = ppg;
    assign PP_oe     = p_en & !SLAVE;
    assign PRERR_out = prerr;
    assign PRERR_oe  = !SLAVE;
endmodule
