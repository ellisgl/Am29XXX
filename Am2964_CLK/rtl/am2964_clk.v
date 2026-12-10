`default_nettype none
// Am2964_CLK: a clocked version of the Am2964 dynamic memory controller
// (../Am2964) for synchronous FPGA designs. The pins and logic are the
// Am2964's (../Am2964/rtl/am2964_core.v), plus CLK.
//
//  * Input latches (A0-A15, RSEL0-1): a register with a flow-through path.
//    While LE is HIGH the inputs pass straight through; otherwise the value
//    captured at the last rising CLK edge with LE HIGH is shown.
//  * Refresh counter: synchronous. CLK samples (RFSH_n | RASI_n). A sampled
//    LOW-to-HIGH change ends a refresh cycle and advances the counter at that
//    edge. CLR_n is sampled too, and clears the counter at the edge.
// The strobes must be synchronous to CLK, and each LOW must span at least one
// rising edge. The counter changes at the edge that sees the strobe rise, not
// at the strobe itself.
module am2964_clk (
    input  wire        CLK,
    input  wire [15:0] A,
    input  wire [1:0]  RSEL,
    input  wire        LE,
    input  wire        MSEL,
    input  wire        RFSH_n,
    input  wire        RASI_n,
    input  wire        CASI_n,
    input  wire        CLR_n,
    input  wire        TC128,
    output wire [7:0]  Q,
    output wire [3:0]  RAS_n,
    output wire        CASO_n,
    output wire        TC_n
);
    wire [7:0] row, col, cnt;
    wire [1:0] bank;

    am2964_clk_latch #(8) u_row  (.CLK(CLK), .LE(LE), .D(A[7:0]),  .Q(row));
    am2964_clk_latch #(8) u_col  (.CLK(CLK), .LE(LE), .D(A[15:8]), .Q(col));
    am2964_clk_latch #(2) u_bank (.CLK(CLK), .LE(LE), .D(RSEL),    .Q(bank));

    am2964_clk_refresh_counter u_rc (.CLK(CLK), .RFSH_n(RFSH_n), .RASI_n(RASI_n),
                                     .CLR_n(CLR_n), .CNT(cnt));

    am2964_core u_core (.row(row), .col(col), .bank(bank), .cnt(cnt), .MSEL(MSEL),
                        .RFSH_n(RFSH_n), .RASI_n(RASI_n), .CASI_n(CASI_n), .TC128(TC128),
                        .Q(Q), .RAS_n(RAS_n), .CASO_n(CASO_n), .TC_n(TC_n));
endmodule
