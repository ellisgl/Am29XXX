`default_nettype none
// Am2964B/C dynamic memory controller (AMD 1985 Bipolar Microprocessor Logic
// and Interface databook, pp. 4-52..4-65; docs/Am2964B-C_1985-databook.pdf).
//
// The logic is in am2964_core.v; this file holds the storage. ../Am2964_CLK
// has the clocked version. Like the original, it has no clock:
//   * 18 transparent input latches (A0-A7 row, A8-A15 column, RSEL0-1),
//     open while LE is HIGH. They are written as SystemVerilog always_latch,
//     so read this file as SystemVerilog (iverilog -g2012, yosys
//     read_verilog -sv).
//   * an 8-bit refresh counter. CLR_n LOW clears it to zero, asynchronously.
//     It advances when a refresh cycle ends: the first rising edge of RFSH_n
//     or RASI_n while both are LOW. That is the rising edge of
//     (RFSH_n | RASI_n).
//
// The output multiplexer inverts the counter, so the refresh address on Q
// reads FF after a clear and counts down. TC_n goes LOW at refresh address 00
// (also at 80 in 128-line mode).
//
// A15 at +12V (through 1K) selects 128-line terminal count on the real part.
// Here that is the separate input TC128. A15 is then a don't-care address
// bit, as it is on a 16K-RAM board.
module am2964 (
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

    am2964_latch #(8) u_row  (.LE(LE), .D(A[7:0]),  .Q(row));
    am2964_latch #(8) u_col  (.LE(LE), .D(A[15:8]), .Q(col));
    am2964_latch #(2) u_bank (.LE(LE), .D(RSEL),    .Q(bank));

    am2964_refresh_counter u_rc (.RFSH_n(RFSH_n), .RASI_n(RASI_n), .CLR_n(CLR_n), .CNT(cnt));

    am2964_core u_core (.row(row), .col(col), .bank(bank), .cnt(cnt), .MSEL(MSEL),
                        .RFSH_n(RFSH_n), .RASI_n(RASI_n), .CASI_n(CASI_n), .TC128(TC128),
                        .Q(Q), .RAS_n(RAS_n), .CASO_n(CASO_n), .TC_n(TC_n));
endmodule
