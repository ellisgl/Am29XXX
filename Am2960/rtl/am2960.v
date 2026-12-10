`default_nettype none
// Am2960 16-bit error detection and correction unit (AMD 1985 Bipolar
// Microprocessor Logic and Interface databook, pp. 4-5..4-37;
// docs/Am2960-2960A_1985-databook.pdf).
//
// The logic is in am2960_core.v (written from the "Functional Equations"
// section); this file holds the latches and pins. ../Am2960_CLK has the
// clocked version.
//
// The chip has no clock. Its four storage elements are transparent latches,
// and they are modelled as latches (SystemVerilog always_latch, so read this
// file as SystemVerilog: iverilog -g2012, yosys read_verilog -sv):
//   Data Input Latch   (16)  LE_IN;  forced to zero in Initialize mode
//   Check Bit Latch    (7)   LE_IN;  forced transparent in CODE ID 011
//   Diagnostic Latch   (16)  LE_DIAG
//   Data Output Latch  (16)  LE_OUT
//
// Pins: the DATA lines are split into DATA_in / DATA_out with an enable
// per byte (HIGH = driving); SC likewise. Control inputs keep the pin
// polarity: GENERATE_n LOW = generate check bits; OE_*_n LOW = drive.
// SC0..SC6 carry SX, S0, S1, S2, S4, S8, S16 (or CX..C16).
module am2960 (
    input  wire [15:0] DATA_in,
    output wire [15:0] DATA_out,
    output wire        DATA_oe0,        // byte 0 (DATA0-7) driven
    output wire        DATA_oe1,        // byte 1 (DATA8-15) driven
    input  wire [6:0]  CB,
    output wire [6:0]  SC,
    output wire        SC_oe,
    output wire        ERROR_n,
    output wire        MULT_n,
    input  wire        LE_IN,
    input  wire        LE_OUT,
    input  wire        LE_DIAG,
    input  wire        GENERATE_n,
    input  wire        CORRECT,
    input  wire        PASS_THRU,
    input  wire [1:0]  DIAG_MODE,
    input  wire [2:0]  CODE_ID,
    input  wire        OE_BYTE0_n,
    input  wire        OE_BYTE1_n,
    input  wire        OE_SC_n
);
    wire [15:0] dil, dol;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [15:0] dl;                     // bit 15 is a don't-care (Table VI)
    /* verilator lint_on UNUSEDSIGNAL */
    wire [6:0]  cl;

    wire        init, cl_open;
    wire [15:0] dol_in;

    am2960_core u_core (.d(dil), .c(cl), .dl(dl), .CB(CB), .GENERATE_n(GENERATE_n),
                        .CORRECT(CORRECT), .PASS_THRU(PASS_THRU), .DIAG_MODE(DIAG_MODE),
                        .CODE_ID(CODE_ID), .SC(SC), .ERROR_n(ERROR_n), .MULT_n(MULT_n),
                        .dol_in(dol_in), .init(init), .cl_open(cl_open));

    // ------------------------------------------------------------ latches
    am2960_latch #(16) u_dil (.EN(LE_IN),           .CLR(init), .D(DATA_in), .Q(dil));
    am2960_latch #(7)  u_cl  (.EN(LE_IN || cl_open), .CLR(1'b0), .D(CB),      .Q(cl));
    am2960_latch #(16) u_dl  (.EN(LE_DIAG),         .CLR(1'b0), .D(DATA_in), .Q(dl));
    am2960_latch #(16) u_dol (.EN(LE_OUT),          .CLR(1'b0), .D(dol_in),  .Q(dol));

    assign DATA_out = dol;
    assign DATA_oe0 = !OE_BYTE0_n;
    assign DATA_oe1 = !OE_BYTE1_n;
    assign SC_oe    = !OE_SC_n;
endmodule
