`default_nettype none
// Am29705 A-port data latch: transparent while LE is HIGH, holding while LE
// is LOW. A-LO LOW forces it LOW (cleared, so it stays LOW once closed).
// Written as always_latch: read this file as SystemVerilog.
module am29705_a_latch (
    input  wire       LE,
    input  wire       ALO_n,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always_latch
        if (!ALO_n) Q = 4'h0;
        else if (LE) Q = D;
endmodule
