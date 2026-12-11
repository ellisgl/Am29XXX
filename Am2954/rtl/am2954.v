`default_nettype none
// Am2954 octal register with three-state outputs, 1985 data book. The Y port
// is split into Y / Y_oe. Fully clocked: no _CLK part.
module am2954 (
    input  wire       CP,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2954_register u_reg (.CP(CP), .D(D), .Q(q));
    am2954_output #(.INV(0)) u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
