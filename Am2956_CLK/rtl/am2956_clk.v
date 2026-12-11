`default_nettype none
// Am2956_CLK: the Am2956 (../Am2956/rtl) with its latches as flip-flops loading
// at CLK's rising edge while G is HIGH. One clock, no latches.
module am2956_clk (
    input  wire       CLK,
    input  wire       G,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2956_clk_register u_reg (.CLK(CLK), .G(G), .D(D), .Q(q));
    am2956_output #(.INV(0)) u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
