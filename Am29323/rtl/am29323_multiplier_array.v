`default_nettype none
// Am29323 32 x 32 multiplier array. TCX and TCY HIGH make X and Y two's
// complement, LOW unsigned. The 64-bit product is two's complement when
// either input is, unsigned when both are.
module am29323_multiplier_array (
    input  wire [31:0] X,
    input  wire [31:0] Y,
    input  wire        TCX,
    input  wire        TCY,
    output wire [63:0] P
);
    wire signed [32:0] sx = {TCX & X[31], X};
    wire signed [32:0] sy = {TCY & Y[31], Y};
    /* verilator lint_off UNUSEDSIGNAL */
    wire signed [65:0] p66 = sx * sy;      // bits 65:64 are sign copies
    /* verilator lint_on UNUSEDSIGNAL */
    assign P = p66[63:0];
endmodule
