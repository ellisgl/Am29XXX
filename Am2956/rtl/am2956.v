`default_nettype none
// Am2956 octal latch with three-state outputs, 1985 data book. The Y port
// is split into Y / Y_oe. The latches are level sensitive; ../Am2956_CLK is
// the clocked part.
module am2956 (
    input  wire       G,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2956_latch u_reg (.G(G), .D(D), .Q(q));
    am2956_output #(.INV(0)) u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
