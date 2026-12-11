`default_nettype none
// Am2922 eight-input multiplexer with control register (1985 datasheet).
// Active-LOW pins end in _n. Y is three-state: Y is the value, Y_oe its enable.
module am2922 (
    input  wire       CP,
    input  wire [7:0] D,
    input  wire       A,
    input  wire       B,
    input  wire       C,
    input  wire       POL,
    input  wire       RE_n,
    input  wire       CLR_n,
    input  wire       ME_n,
    input  wire       OE_n,
    output wire       Y,
    output wire       Y_oe
);
    wire [2:0] q_sel;
    wire       q_pol, m;
    am2922_control_register u_reg (.CP(CP), .RE_n(RE_n), .CLR_n(CLR_n), .SEL({C, B, A}),
                                   .POL(POL), .Q_SEL(q_sel), .Q_POL(q_pol));
    am2922_multiplexer u_mux (.D(D), .SEL(q_sel), .ME_n(ME_n), .M(m));
    am2922_output u_out (.M(m), .POL(q_pol), .OE_n(OE_n), .Y(Y), .Y_oe(Y_oe));
endmodule
