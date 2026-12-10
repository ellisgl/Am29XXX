`default_nettype none
// Am29325 32-bit floating-point processor (AMD 1988 data book, Figures 1-4).
// F0-F31 are split into F_out and two enables: F_oe_lo for F0-F15 and
// F_oe_hi for F16-F31 (they differ only in the 16-bit I/O mode).
// I[4:0] is I4..I0; IEEE is IEEE/DEC; RND is {RND1, RND0}; PROJ is PROJ/AFF.
module am29325 (
    input  wire        CLK,
    input  wire [4:0]  I,
    input  wire        IEEE,
    input  wire [1:0]  RND,
    input  wire        PROJ,
    input  wire        S16,        // S16/32
    input  wire        ONEBUS,
    input  wire        FT0,
    input  wire        FT1,
    input  wire        ENR_n,
    input  wire        ENS_n,
    input  wire        ENF_n,
    input  wire        OE_n,
    input  wire [31:0] R,
    input  wire [31:0] S,
    output wire [31:0] F_out,
    output wire        F_oe_lo,
    output wire        F_oe_hi,
    output wire        INVALID,
    output wire        OVERFLOW,
    output wire        UNDERFLOW,
    output wire        INEXACT,
    output wire        ZERO,
    output wire        NAN
);
    wire [31:0] rin, sin, rd, r_op, s_op, sp, falu, freg;
    wire [5:0]  flalu, flout;

    am29325_io_mux     u_io  (.CLK(CLK), .S16(S16), .ONEBUS(ONEBUS), .RBUS(R), .SBUS(S),
                              .RIN(rin), .SIN(sin));
    am29325_r_mux      u_rm  (.I4(I[4]), .RIN(rin), .FALU(falu), .D(rd));
    am29325_input_regs u_in  (.CLK(CLK), .ENR_n(ENR_n), .ENS_n(ENS_n), .FT0(FT0), .RD(rd), .SD(sin),
                              .RBUS(R), .SBUS(S), .R(r_op), .S(s_op));
    am29325_s_mux      u_sm  (.I3(I[3]), .S(s_op), .FREG(freg), .SP(sp));
    am29325_alu        u_alu (.OP(I[2:0]), .IEEE(IEEE), .RND(RND), .PROJ(PROJ), .R(r_op), .S(sp),
                              .F(falu), .FLAGS(flalu));
    am29325_output_regs u_out (.CLK(CLK), .ENF_n(ENF_n), .FT1(FT1), .FALU(falu), .FLALU(flalu),
                               .FREG(freg), .FOUT(F_out), .FLOUT(flout));
    am29325_f_bus      u_fb  (.CLK(CLK), .OE_n(OE_n), .S16(S16), .OE_LO(F_oe_lo), .OE_HI(F_oe_hi));

    assign {INVALID, OVERFLOW, UNDERFLOW, INEXACT, ZERO, NAN} = flout;
endmodule
