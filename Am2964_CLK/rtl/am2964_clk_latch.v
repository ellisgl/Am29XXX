`default_nettype none
// Am2964_CLK input register: a register with a flow-through path in place of
// one of the Am2964's input latches. While LE is HIGH, Q follows D; otherwise
// Q is the value captured at the last rising CLK edge.
module am2964_clk_latch #(
    parameter W = 8
) (
    input  wire         CLK,
    input  wire         LE,
    input  wire [W-1:0] D,
    output wire [W-1:0] Q
);
    reg [W-1:0] R;
    assign Q = LE ? D : R;
    always @(posedge CLK)
        R <= Q;
endmodule
