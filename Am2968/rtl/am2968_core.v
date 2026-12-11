`default_nettype none
// Am2968 core: everything after the input latches and refresh counters (the
// output multiplexer, decoders and 3-state enable), shared with Am2968_CLK.
module am2968_core (
    input  wire       CS_n,
    input  wire       OE_n,
    input  wire [1:0] MC,
    input  wire       MSEL,
    input  wire       RASI,
    input  wire       CASI,
    input  wire [8:0] ROW_L,
    input  wire [8:0] COL_L,
    input  wire [1:0] BANK_L,
    input  wire [8:0] ROW_C,
    input  wire [8:0] COL_C,
    input  wire [1:0] BANK_C,
    output wire [8:0] Q,
    output wire [3:0] RAS_n,
    output wire [3:0] CAS_n,
    output wire       OUT_oe
);
    am2968_address_mux u_mux (.CS_n(CS_n), .MC(MC), .MSEL(MSEL), .ROW_L(ROW_L), .COL_L(COL_L),
                              .ROW_C(ROW_C), .COL_C(COL_C), .Q(Q));
    am2968_ras_decoder u_ras (.RASI(RASI), .CS_n(CS_n), .MC(MC), .BANK(BANK_L), .RAS_n(RAS_n));
    am2968_cas_decoder u_cas (.CASI(CASI), .CS_n(CS_n), .MC(MC), .BANK_L(BANK_L),
                              .BANK_C(BANK_C), .CAS_n(CAS_n));
    assign OUT_oe = !OE_n;
endmodule
