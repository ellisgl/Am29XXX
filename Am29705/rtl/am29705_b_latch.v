`default_nettype none
// Am29705 B-port data latch: transparent while LE is HIGH, holding while LE
// is LOW. Written as always_latch: read this file as SystemVerilog.
module am29705_b_latch (
    input  wire       LE,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always_latch
        if (LE) Q = D;
endmodule
