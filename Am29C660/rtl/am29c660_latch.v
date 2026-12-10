`default_nettype none
// Am29C660 latch: transparent while LE is HIGH, holding while LE is LOW, and
// held at zero while CLR is HIGH (the Data Input Latch in Initialize). Used
// for the Data Input, Check Bit Input, Diagnostic and Data Output latches.
// Written as always_latch: read this file as SystemVerilog.
module am29c660_latch #(parameter W = 32) (
    input  wire         LE,
    input  wire         CLR,
    input  wire [W-1:0] D,
    output reg  [W-1:0] Q
);
    always_latch
        if (CLR)
            Q = {W{1'b0}};
        else if (LE)
            Q = D;
endmodule
