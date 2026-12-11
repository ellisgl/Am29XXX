`default_nettype none
// Am29705_CLK output register (one per port), in place of the chip's
// transparent latch: loads the RAM port on the rising CLK edge while LE is
// HIGH, holds while LE is LOW, and clears on the edge while CLR (A-LO on the
// A port) is active.
module am29705_clk_register (
    input  wire       CLK,
    input  wire       LE,
    input  wire       CLR,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CLK)
        if (CLR) Q <= 4'h0;
        else if (LE) Q <= D;
endmodule
