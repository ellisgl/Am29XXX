`default_nettype none
// Am29323 67-bit adder: the shifter output plus the product, extended to 67
// bits (sign-extended when either input is two's complement), plus 2^31 when
// RND is HIGH (a 1 added to the most significant of the lower 32 bits).
module am29323_adder (
    input  wire [66:0] A,
    input  wire [63:0] PROD,
    input  wire        SIGNED,
    input  wire        RND,
    output wire [66:0] S
);
    wire [66:0] pe = {{3{SIGNED & PROD[63]}}, PROD};
    assign S = A + pe + {35'd0, RND, 31'd0};
endmodule
