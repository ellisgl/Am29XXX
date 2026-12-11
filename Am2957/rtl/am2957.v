`default_nettype none
// Am2957 octal latch with three-state outputs (inverting), 1985 data book. The Y port
// is split into Y / Y_oe. The latches are level sensitive; ../Am2957_CLK is
// the clocked part.
module am2957 (
    input  wire       G,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2956_latch u_reg (.G(G), .D(D), .Q(q));
    am2956_output #(.INV(1)) u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
