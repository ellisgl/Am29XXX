`default_nettype none
// Am2922 polarity gate and three-state output: Y = M when the polarity
// flip-flop is HIGH, NOT M when it is LOW; enabled by OE LOW.
module am2922_output (
    input  wire M,
    input  wire POL,
    input  wire OE_n,
    output wire Y,
    output wire Y_oe
);
    assign Y    = POL ? M : !M;
    assign Y_oe = !OE_n;
endmodule
