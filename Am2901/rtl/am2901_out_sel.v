`default_nettype none
// Am2901 output data selector: Y is the A port for RAMA, otherwise F.
// F3 and F = 0 are taken from F here too.
module am2901_out_sel (
    input  wire [3:0] A,
    input  wire [3:0] F,
    input  wire        Y_SEL_A,
    input  wire        OE_n,
    output wire [3:0] Y,
    output wire        Y_OE,
    output wire        F3,
    output wire        F_ZERO
);
    assign Y      = Y_SEL_A ? A : F;
    assign Y_OE   = ~OE_n;
    assign F3    = F[3];
    assign F_ZERO = (F == 4'h0);
endmodule
