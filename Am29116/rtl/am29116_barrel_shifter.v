`default_nettype none
// Barrel shifter: rotates D up (toward the MSB) by N places.
//   Word mode: all 16 bits rotate.          Y[i] = D[(i - N) mod 16]
//   Byte mode: only bits [7:0] rotate.       Y[i] = D[(i - N) mod 8], i = 0..7
//              Bits [15:8] pass through unchanged.
//
// In byte mode the upper byte of the Y bus is undefined for rotate, merge and
// compare (AMD's ED29116 course notes show it as "xxxx xxxx"); passing it
// through matches the "Rotated U" line in their example. Only the low byte is
// written to a destination. See docs/datasheet-notes.md, decisions 3 and 5.
module am29116_barrel_shifter (
    input  wire [15:0] D,
    input  wire [3:0]  N,
    input  wire        BYTE,
    output wire [15:0] Y
);
    // Rotate = upper half of a doubled word shifted left.
    /* verilator lint_off UNUSEDSIGNAL */
    wire [31:0] w = {D, D} << N;
    wire [15:0] b = {D[7:0], D[7:0]} << N[2:0];
    /* verilator lint_on UNUSEDSIGNAL */

    assign Y = BYTE ? {D[15:8], b[15:8]} : w[31:16];
endmodule
