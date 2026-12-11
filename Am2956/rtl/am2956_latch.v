`default_nettype none
// Am2956/2957 latches: transparent to D while G is HIGH, holding while it is
// LOW.
module am2956_latch (
    input  wire       G,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always_latch
        if (G) Q = D;
endmodule
