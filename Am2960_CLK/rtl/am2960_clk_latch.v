`default_nettype none
// Am2960_CLK storage element: a register with a flow-through path in place
// of one of the Am2960's transparent latches. While EN is HIGH, Q follows D
// combinationally, as the latch would; otherwise Q is the value captured at
// the last rising CLK edge. CLR forces Q to zero (the Data Input Latch in
// Initialize), and that zero is captured too.
module am2960_clk_latch #(
    parameter W = 16
) (
    input  wire         CLK,
    input  wire         EN,
    input  wire         CLR,
    input  wire [W-1:0] D,
    output wire [W-1:0] Q
);
    reg [W-1:0] R;
    assign Q = CLR ? {W{1'b0}} : (EN ? D : R);
    always @(posedge CLK)
        R <= Q;
endmodule
