`default_nettype none
// Operand decode (part of the operation stage). The value is 1.M x 2^X:
//   IEEE  X = e - 127; e = 0 is zero (denormals are taken as zero of the
//         same sign); e = 255 is infinity (fraction 0) or a NAN, signalling
//         when fraction bit 22 is HIGH.
//   DEC   X = e - 129 (0.1f x 2^(e-128)); e = 0 is zero (sign 0, fraction
//         ignored) or a DEC-reserved operand (sign 1).
module am29325_unpack (
    input  wire [31:0] W,
    input  wire        DEC,
    output wire        SIGN,
    output wire [11:0] X,
    output wire [23:0] M,
    output wire        ZERO,
    output wire        INF,
    output wire        NAN,
    output wire        SNAN,
    output wire        RESV
);
    wire [7:0] e = W[30:23];
    wire       e0 = e == 8'd0, e255 = e == 8'hFF;
    assign SIGN = W[31];
    assign X    = {4'd0, e} - (DEC ? 12'd129 : 12'd127);
    assign M    = {1'b1, W[22:0]};
    assign ZERO = e0 && !(DEC && W[31]);
    assign RESV = DEC && e0 && W[31];
    assign INF  = !DEC && e255 && W[22:0] == 23'd0;
    assign NAN  = !DEC && e255 && W[22:0] != 23'd0;
    assign SNAN = NAN && W[22];
endmodule
