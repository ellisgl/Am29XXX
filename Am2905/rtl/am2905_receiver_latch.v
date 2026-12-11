`default_nettype none
// Am2905/2906/2907 receiver latches: transparent to the bus while RLE is LOW,
// holding while it is HIGH.
module am2905_receiver_latch (
    input  wire       RLE_n,
    input  wire [3:0] BUS,
    output reg  [3:0] Q
);
    always_latch
        if (!RLE_n) Q = BUS;
endmodule
