`default_nettype none
// Am2960 transparent latch: open while EN is HIGH, cleared while CLR is HIGH
// (the Data Input Latch in Initialize). One module for the four latches of
// the block diagram: Data Input, Check Bit Input, Diagnostic, Data Output.
// Written as always_latch: read this file as SystemVerilog.
module am2960_latch #(
    parameter W = 16
) (
    input  wire         EN,
    input  wire         CLR,
    input  wire [W-1:0] D,
    output reg  [W-1:0] Q
);
    always_latch begin
        if (CLR)
            Q = {W{1'b0}};
        else if (EN)
            Q = D;
    end
endmodule
