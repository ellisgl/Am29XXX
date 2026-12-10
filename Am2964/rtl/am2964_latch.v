`default_nettype none
// Am2964 input latch: transparent while LE is HIGH. One module for the row
// address, column address and bank select latches. Written as always_latch:
// read this file as SystemVerilog.
module am2964_latch #(
    parameter W = 8
) (
    input  wire         LE,
    input  wire [W-1:0] D,
    output reg  [W-1:0] Q
);
    always_latch
        if (LE)
            Q = D;
endmodule
