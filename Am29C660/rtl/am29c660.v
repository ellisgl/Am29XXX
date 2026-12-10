`default_nettype none
// Am29C660 CMOS cascadable 32-bit error detection and correction circuit
// (AMD 1990 data book, pp. 6-189..6-221; docs/Am29C660_1990-databook.pdf).
//
// The blocks of the block diagram: the Data Input, Check Bit Input,
// Diagnostic and Data Output latches (am29c660_latch) and the byte output
// buffers here; the logic between them in am29c660_core. The latches are
// transparent while their enables are HIGH, as on the chip;
// ../Am29C660_CLK is the clocked part for synchronous FPGA designs.
//
// DATA is split into DATA_in / DATA_out / DATA_oe (one per byte), SC into
// SC / SC_oe. LE_OUT_GENERATE is the one pin LEOUT/GENERATE: HIGH opens the
// Data Output Latch, LOW selects Generate and holds it.
module am29c660 (
    input  wire [31:0] DATA_in,
    output wire [31:0] DATA_out,
    output wire [3:0]  DATA_oe,
    input  wire [7:0]  CB,
    input  wire        LE_IN,
    input  wire        LE_OUT_GENERATE,
    input  wire        LE_DIAG,
    input  wire [1:0]  CODE_ID,
    input  wire [1:0]  DIAG_MODE,
    input  wire        CORRECT,
    input  wire [3:0]  OE_BYTE_n,
    input  wire        OE_SC_n,
    output wire [7:0]  SC,
    output wire        SC_oe,
    output wire        ERROR_n,
    output wire        MULT_n
);
    wire [31:0] dil, dl, dol_in;
    wire [7:0]  cl;
    wire        init;

    am29c660_latch #(.W(32)) u_dil (.LE(LE_IN), .CLR(init), .D(DATA_in), .Q(dil));
    am29c660_latch #(.W(8))  u_cl  (.LE(LE_IN), .CLR(1'b0), .D(CB), .Q(cl));
    am29c660_latch #(.W(32)) u_dl  (.LE(LE_DIAG), .CLR(1'b0), .D(DATA_in), .Q(dl));
    am29c660_latch #(.W(32)) u_dol (.LE(LE_OUT_GENERATE), .CLR(1'b0), .D(dol_in), .Q(DATA_out));

    am29c660_core u_core (.dil(dil), .cl(cl), .dl(dl), .CB(CB), .CODE_ID(CODE_ID),
        .DIAG_MODE(DIAG_MODE), .CORRECT(CORRECT), .GENERATE_n(LE_OUT_GENERATE),
        .SC(SC), .ERROR_n(ERROR_n), .MULT_n(MULT_n), .dol_in(dol_in), .init(init));

    assign DATA_oe = ~OE_BYTE_n;
    assign SC_oe   = !OE_SC_n;
endmodule
