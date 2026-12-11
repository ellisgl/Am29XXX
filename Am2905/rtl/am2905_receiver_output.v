`default_nettype none
// Am2905/2907 receiver outputs: the latches inverted (so data is non-inverted
// from driver input to receiver output), 3-state on OE.
module am2905_receiver_output (
    input  wire       OE_n,
    input  wire [3:0] Q,
    output wire [3:0] R,
    output wire       R_oe
);
    assign R    = ~Q;
    assign R_oe = !OE_n;
endmodule
