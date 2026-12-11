`default_nettype none
// Am2921 one-of-eight decoder with three-state outputs and polarity control,
// 1985 data book. The Y port is split into Y / Y_oe. Combinational: no _CLK
// part.
module am2921 (
    input  wire       A,
    input  wire       B,
    input  wire       C,
    input  wire       E1_n,
    input  wire       E2_n,
    input  wire       E3,
    input  wire       E4,
    input  wire       POL,
    input  wire       OE1_n,
    input  wire       OE2_n,
    output wire [7:0] Y,
    output wire       Y_oe
);
    wire [7:0] dec;
    am2921_decoder u_dec (.CBA({C, B, A}), .E1_n(E1_n), .E2_n(E2_n), .E3(E3), .E4(E4), .DEC(dec));
    am2921_output u_out (.POL(POL), .OE1_n(OE1_n), .OE2_n(OE2_n), .DEC(dec), .Y(Y), .Y_oe(Y_oe));
endmodule
