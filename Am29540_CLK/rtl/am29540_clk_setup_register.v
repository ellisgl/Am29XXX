`default_nettype none
// Am29540_CLK set-up register: the Am29540's level-sensitive length or type
// latch as a flip-flop, loaded on the rising CP edge while both of its
// enables are LOW.
module am29540_clk_setup_register #(parameter W = 4) (
    input  wire         CP,
    input  wire         SEL_n,
    input  wire         STRB_n,
    input  wire [W-1:0] D,
    output reg  [W-1:0] Q
);
    always @(posedge CP)
        if (!SEL_n && !STRB_n) Q <= D;
endmodule
