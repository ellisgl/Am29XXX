`default_nettype none
// Am29C101 output data selector: Y is the A port for RAMA, otherwise F.
// F15 and F = 0 are taken from F here too.
module am29101_out_sel (
    input  wire [15:0] A,
    input  wire [15:0] F,
    input  wire        Y_SEL_A,
    input  wire        OE_n,
    output wire [15:0] Y,
    output wire        Y_OE,
    output wire        F15,
    output wire        F_ZERO
);
    assign Y      = Y_SEL_A ? A : F;
    assign Y_OE   = ~OE_n;
    assign F15    = F[15];
    assign F_ZERO = (F == 16'h0);
endmodule
