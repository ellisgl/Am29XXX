`default_nettype none
// Am2918 quad D register with standard and three-state outputs, 1985 data
// book. The Y port is split into Y / Y_oe. Fully clocked: no _CLK part.
module am2918 (
    input  wire       CP,
    input  wire [3:0] D,
    input  wire       OE_n,
    output wire [3:0] Q,
    output wire [3:0] Y,
    output wire       Y_oe
);
    am2918_register u_reg (.CP(CP), .D(D), .Q(Q));
    am2918_output u_out (.OE_n(OE_n), .Q(Q), .Y(Y), .Y_oe(Y_oe));
endmodule
