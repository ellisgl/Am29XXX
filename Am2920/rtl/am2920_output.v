`default_nettype none
// Am2920 three-state outputs: the register data on Y, enabled while OE is LOW.
module am2920_output (
    input  wire       OE_n,
    input  wire [7:0] Q,
    output wire [7:0] Y,
    output wire       Y_oe
);
    assign Y    = Q;
    assign Y_oe = !OE_n;
endmodule
