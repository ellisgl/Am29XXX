`default_nettype none
// Am29C660_CLK storage element in place of a transparent latch: a register
// R with a flow-through path. Q = 0 while CLR is HIGH, else D while LE is
// HIGH, else R; R takes Q on every rising CLK edge. With the enables
// synchronous to CLK it behaves like the open latch with no added latency,
// and holds what it had at the last edge once LE goes LOW.
module am29c660_clk_latch #(parameter W = 32) (
    input  wire         CLK,
    input  wire         LE,
    input  wire         CLR,
    input  wire [W-1:0] D,
    output wire [W-1:0] Q
);
    reg [W-1:0] R;

    assign Q = CLR ? {W{1'b0}} : LE ? D : R;

    always @(posedge CLK)
        R <= Q;
endmodule
