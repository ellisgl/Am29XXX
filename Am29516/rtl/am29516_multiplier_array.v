`default_nettype none
// Am29516 / Am29517 multiplier array and format adjust: the 32-bit product of
// X and Y, each two's complement (mode HIGH) or unsigned (LOW), rounded when
// RND is set by adding 1 just below the MSP. FA HIGH gives the full product
// (MSP = bits 31-16, LSP = bits 15-0); FA LOW the left-shifted 31-bit product
// with the sign replicated in LSP bit 15 (MSP = bits 30-15).
module am29516_multiplier_array (
    input  wire [15:0] X,
    input  wire        XM,
    input  wire [15:0] Y,
    input  wire        YM,
    input  wire        RND,
    input  wire        FA,
    output wire [15:0] MSP,
    output wire [15:0] LSP
);
    wire signed [16:0] xs = {XM & X[15], X};
    wire signed [16:0] ys = {YM & Y[15], Y};
    // The 34-bit product fits in 32 bits for every mode (the -1 x -1 corner
    // included), so only its low 32 bits are kept.
    wire signed [31:0] prod = 32'(xs * ys);
    wire [31:0] half = RND ? (FA ? 32'h0000_8000 : 32'h0000_4000) : 32'h0;
    wire [31:0] p = prod + half;
    assign MSP = FA ? p[31:16] : p[30:15];
    assign LSP = FA ? p[15:0] : {p[31], p[14:0]};
endmodule
