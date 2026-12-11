`default_nettype none
// Am2968_CLK: the Am2968 dynamic memory controller on one clock. The input
// latches are registers loaded on CLK while LE is HIGH, and the refresh
// counters step on the CLK edge after RASI falls. The outputs are the
// Am2968's (../Am2968/rtl/am2968_core.v) and stay combinational in RASI, CASI,
// MSEL, MC and CS.
module am2968_clk (
    input  wire        CLK,
    input  wire [17:0] A,
    input  wire [1:0]  SEL,
    input  wire        LE,
    input  wire        MSEL,
    input  wire        CS_n,
    input  wire        OE_n,
    input  wire [1:0]  MC,
    input  wire        RASI,
    input  wire        CASI,
    output wire [8:0]  Q,
    output wire [3:0]  RAS_n,
    output wire [3:0]  CAS_n,
    output wire        OUT_oe
);
    wire [8:0] row_l, col_l, row_c, col_c;
    wire [1:0] bank_l, bank_c;
    wire       fall;
    am2968_clk_address_register u_lat (.CLK(CLK), .LE(LE), .A(A), .SEL(SEL), .ROW(row_l),
                                       .COL(col_l), .BANK(bank_l));
    am2968_clk_ras_edge u_edge (.CLK(CLK), .RASI(RASI), .FALL(fall));
    am2968_clk_refresh_counter u_cnt (.CLK(CLK), .FALL(fall), .MC(MC), .ROW(row_c), .COL(col_c),
                                      .BANK(bank_c));
    am2968_core u_core (.CS_n(CS_n), .OE_n(OE_n), .MC(MC), .MSEL(MSEL), .RASI(RASI), .CASI(CASI),
                        .ROW_L(row_l), .COL_L(col_l), .BANK_L(bank_l), .ROW_C(row_c),
                        .COL_C(col_c), .BANK_C(bank_c), .Q(Q), .RAS_n(RAS_n), .CAS_n(CAS_n),
                        .OUT_oe(OUT_oe));
endmodule
