`default_nettype none
// Am2955 octal register with three-state outputs (inverting), 1985 data book. The Y port
// is split into Y / Y_oe. Fully clocked: no _CLK part.
module am2955 (
    input  wire       CP,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2954_register u_reg (.CP(CP), .D(D), .Q(q));
    am2954_output #(.INV(1)) u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
