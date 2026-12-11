`default_nettype none
// Am29521 multilevel pipeline register, 1985 data book (the Am29520 with
// first-level-only loads; the output mux is ../Am29520/rtl/am29520_output_mux.v). The 3-state Y port is
// split into Y / Y_oe. S is {S1, S0}.
module am29521 (
    input  wire       CLK,
    input  wire [1:0] I,
    input  wire [7:0] D,
    input  wire [1:0] S,
    input  wire       OE_n,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] a1, a2, b1, b2;
    am29521_registers u_reg (.CLK(CLK), .I(I), .D(D), .A1(a1), .A2(a2), .B1(b1), .B2(b2));
    am29520_output_mux u_mux (.S(S), .OE_n(OE_n), .A1(a1), .A2(a2), .B1(b1), .B2(b2), .Y(Y),
                              .Y_oe(Y_oe));
endmodule
