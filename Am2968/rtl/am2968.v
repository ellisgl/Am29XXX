`default_nettype none
// Am2968 dynamic memory controller, 1985 data book. MC is {MC1, MC0}, SEL is
// {SEL1, SEL0}. All outputs (Q, RAS_n, CAS_n) are 3-state on OE, shown by
// OUT_oe. The input latches are level sensitive; ../Am2968_CLK is the clocked
// part.
module am2968 (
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
    am2968_address_latch u_lat (.LE(LE), .A(A), .SEL(SEL), .ROW(row_l), .COL(col_l),
                                .BANK(bank_l));
    am2968_refresh_counter u_cnt (.RASI(RASI), .MC(MC), .ROW(row_c), .COL(col_c), .BANK(bank_c));
    am2968_core u_core (.CS_n(CS_n), .OE_n(OE_n), .MC(MC), .MSEL(MSEL), .RASI(RASI), .CASI(CASI),
                        .ROW_L(row_l), .COL_L(col_l), .BANK_L(bank_l), .ROW_C(row_c),
                        .COL_C(col_c), .BANK_C(bank_c), .Q(Q), .RAS_n(RAS_n), .CAS_n(CAS_n),
                        .OUT_oe(OUT_oe));
endmodule
