`default_nettype none
// Am2918 three-state outputs: the register data on Y, enabled while OE is LOW.
module am2918_output (
    input  wire       OE_n,
    input  wire [3:0] Q,
    output wire [3:0] Y,
    output wire       Y_oe
);
    assign Y    = Q;
    assign Y_oe = !OE_n;
endmodule
