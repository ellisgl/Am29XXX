`default_nettype none
// Am29334_CLK output data register (one per side), in place of the chip's
// transparent latch: loads the RAM data on the rising CLK edge while LE is
// HIGH and holds it while LE is LOW.
module am29334_clk_register (
    input  wire        CLK,
    input  wire        LE,
    input  wire [17:0] D,
    output reg  [17:0] Q
);
    always @(posedge CLK)
        if (LE)
            Q <= D;
endmodule
