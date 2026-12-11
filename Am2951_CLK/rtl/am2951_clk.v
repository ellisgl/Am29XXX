`default_nettype none
// Am2951_CLK: the Am2951 (../Am2951/rtl) on one clock. CER and CES are the
// registers' load enables at CLK's rising edge, and a flag clears at the
// CLK edge where its CLR is first seen HIGH (am2950_clk_flag). One clock,
// no other edges.
module am2951_clk (
    input  wire       CLK,
    input  wire       CER_n,
    input  wire       CES_n,
    input  wire       CLRR,
    input  wire       CLRS,
    input  wire       OEBR_n,
    input  wire       OEAS_n,
    input  wire [7:0] A_in,
    input  wire [7:0] B_in,
    output wire [7:0] A_out,
    output wire       A_oe,
    output wire [7:0] B_out,
    output wire       B_oe,
    output wire       FR,
    output wire       FS
);
    wire [7:0] r, s, a, b;
    am2950_register u_r (.CP(CLK), .CE_n(CER_n), .D(a), .Q(r));
    am2950_register u_s (.CP(CLK), .CE_n(CES_n), .D(b), .Q(s));
    am2950_output #(.INV(1)) u_b (.OE_n(OEBR_n), .Q(r), .BUS_in(B_in), .Y(B_out), .Y_oe(B_oe), .BUS(b));
    am2950_output #(.INV(1)) u_a (.OE_n(OEAS_n), .Q(s), .BUS_in(A_in), .Y(A_out), .Y_oe(A_oe), .BUS(a));
    am2950_clk_flag u_fr (.CLK(CLK), .CE_n(CER_n), .CLR(CLRR), .F(FR));
    am2950_clk_flag u_fs (.CLK(CLK), .CE_n(CES_n), .CLR(CLRS), .F(FS));
endmodule
