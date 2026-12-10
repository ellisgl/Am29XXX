`default_nettype none
// Rounding stage (data book Figure 1, Table 5): rounds the infinitely
// precise result to 24 significant bits (exponent unbounded) or, for
// FP-TO-INT, to an integer. RND 0 nearest (IEEE: ties to even; DEC: ties
// away from zero), 1 toward -inf, 2 toward +inf, 3 toward 0.
module am29325_rounding (
    input  wire        DEC,
    input  wire [1:0]  RND,
    input  wire        SIGN,
    input  wire [11:0] X,
    input  wire [63:0] MAN,
    input  wire        STICKY,
    input  wire        IDEST,
    output wire [11:0] XR,
    output wire [22:0] MR,         // fraction of the rounded mantissa
    output wire        INEXACT,
    output wire [31:0] INT,
    output wire        INT_OVF
);
    // every input is an argument, so continuous assignments see changes
    function automatic up(input [1:0] rnd, input dec, input neg, input lsb, input g, input rest);
        case (rnd)
            2'd0: up = g && (rest || lsb || dec);
            2'd1: up = neg && (g || rest);
            2'd2: up = !neg && (g || rest);
            default: up = 1'b0;
        endcase
    endfunction

    // floating-point destination
    wire        g_f    = MAN[39];
    wire        rest_f = |MAN[38:0] || STICKY;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [24:0] kr     = {1'b0, MAN[63:40]} + {24'd0, up(RND, DEC, SIGN, MAN[40], g_f, rest_f)};
    /* verilator lint_on UNUSEDSIGNAL */
    assign MR = kr[24] ? 23'd0 : kr[22:0];
    assign XR = X + {11'd0, kr[24]};

    // integer destination: weight 2^X at MAN[63] moves to bit 32 + X
    wire        big   = !X[11] && X > 12'd31;
    wire        tiny  = X[11] && $signed(X) < -12'sd32;
    wire [5:0]  sh    = 6'd31 - X[5:0];
    wire [127:0] iv   = {MAN, 64'd0} >> sh;
    wire [31:0] ip    = tiny ? 32'd0 : iv[127:96];
    wire        g_i   = !tiny && iv[95];
    wire        rest_i = tiny || |iv[94:0];
    wire [32:0] mag   = {1'b0, ip} + {32'd0, up(RND, DEC, SIGN, ip[0], g_i, rest_i)};
    assign INT_OVF = big || (SIGN ? mag > 33'h080000000 : mag > 33'h07FFFFFFF);
    assign INT     = SIGN ? (32'd0 - mag[31:0]) : mag[31:0];

    assign INEXACT = IDEST ? (g_i || rest_i) : (g_f || rest_f);
endmodule
