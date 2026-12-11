`default_nettype none
// Am2920 octal D flip-flop with clear, clock enable and three-state control,
// 1985 data book. The Y port is split into Y / Y_oe. The clear is
// asynchronous, as the datasheet has it; FPGA flip-flops have asynchronous
// resets, so there is no _CLK part.
module am2920 (
    input  wire       CP,
    input  wire       CLR_n,
    input  wire       E_n,
    input  wire       OE_n,
    input  wire [7:0] D,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] q;
    am2920_register u_reg (.CP(CP), .CLR_n(CLR_n), .E_n(E_n), .D(D), .Q(q));
    am2920_output u_out (.OE_n(OE_n), .Q(q), .Y(Y), .Y_oe(Y_oe));
endmodule
