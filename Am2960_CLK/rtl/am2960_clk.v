`default_nettype none
// Am2960_CLK: a clocked version of the Am2960 EDC unit (../Am2960) for
// synchronous FPGA designs. The pins and logic are the Am2960's: the logic is
// ../Am2960/rtl/am2960_core.v. Only the storage differs.
//
// Each of the chip's four transparent latches becomes a register with a
// flow-through path. While its enable is HIGH the output follows the input,
// combinationally, as the latch would. Otherwise it shows the value captured
// at the last rising CLK edge with the enable HIGH. With the latch enables
// and data synchronous to CLK this behaves cycle for cycle like the chip,
// with no added latency, no latches and no combinational loops:
//   Data Input Latch   (16)  LE_IN;  cleared in Initialize mode
//   Check Bit Latch    (7)   LE_IN;  forced open in CODE ID 011
//   Diagnostic Latch   (16)  LE_DIAG
//   Data Output Latch  (16)  LE_OUT
// The only difference from the chip is a glitch the chip can't avoid: a
// Diagnostic-Latch change seen before LE_DIAG opens (see the docs).
module am2960_clk (
    input  wire        CLK,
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
    wire [15:0] dil, dl, dol;
    wire [6:0]  cl;
    wire        init, cl_open;
    wire [15:0] dol_in;

    am2960_core u_core (.d(dil), .c(cl), .dl(dl), .CB(CB), .GENERATE_n(GENERATE_n),
                        .CORRECT(CORRECT), .PASS_THRU(PASS_THRU), .DIAG_MODE(DIAG_MODE),
                        .CODE_ID(CODE_ID), .SC(SC), .ERROR_n(ERROR_n), .MULT_n(MULT_n),
                        .dol_in(dol_in), .init(init), .cl_open(cl_open));

    // Flow-through registers in place of the four latches.
    am2960_clk_latch #(16) u_dil (.CLK(CLK), .EN(LE_IN),            .CLR(init), .D(DATA_in), .Q(dil));
    am2960_clk_latch #(7)  u_cl  (.CLK(CLK), .EN(LE_IN || cl_open), .CLR(1'b0), .D(CB),      .Q(cl));
    am2960_clk_latch #(16) u_dl  (.CLK(CLK), .EN(LE_DIAG),          .CLR(1'b0), .D(DATA_in), .Q(dl));
    am2960_clk_latch #(16) u_dol (.CLK(CLK), .EN(LE_OUT),           .CLR(1'b0), .D(dol_in),  .Q(dol));

    assign DATA_out = dol;
    assign DATA_oe0 = !OE_BYTE0_n;
    assign DATA_oe1 = !OE_BYTE1_n;
    assign SC_oe    = !OE_SC_n;
endmodule
