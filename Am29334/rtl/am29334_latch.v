`default_nettype none
// Am29334 output data latch (one per side): transparent while LE is HIGH,
// holding the last RAM data while LE is LOW. Written as always_latch: read
// this file as SystemVerilog.
module am29334_latch (
    input  wire        LE,
    input  wire [17:0] D,
    output reg  [17:0] Q
);
    always_latch
        if (LE)
            Q = D;
endmodule
