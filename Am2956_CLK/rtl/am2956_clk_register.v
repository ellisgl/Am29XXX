`default_nettype none
// Am2956_CLK/2957_CLK register: the latches as flip-flops, loading D at CLK's
// rising edge while G is HIGH.
module am2956_clk_register (
    input  wire       CLK,
    input  wire       G,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CLK) if (G) Q <= D;
endmodule
