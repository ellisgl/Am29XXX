`default_nettype none
// Am2951 eight-bit bidirectional I/O port with handshake (inverting), 1985 data book.
// Two back-to-back registers: R loads from the A bus and drives B; S loads
// from B and drives A. Each bus is <bus>_in / <bus>_out / <bus>_oe, and a
// register loading from a bus this chip drives sees that drive.
// The FR and FS flags set when their register loads and clear on a
// rising CLR edge; ../Am2951_CLK is the one-clock part.
module am2951 (
    input  wire       CPR,
    input  wire       CPS,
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
    am2950_register u_r (.CP(CPR), .CE_n(CER_n), .D(a), .Q(r));
    am2950_register u_s (.CP(CPS), .CE_n(CES_n), .D(b), .Q(s));
    am2950_output #(.INV(1)) u_b (.OE_n(OEBR_n), .Q(r), .BUS_in(B_in), .Y(B_out), .Y_oe(B_oe), .BUS(b));
    am2950_output #(.INV(1)) u_a (.OE_n(OEAS_n), .Q(s), .BUS_in(A_in), .Y(A_out), .Y_oe(A_oe), .BUS(a));
    am2950_flag u_fr (.CP(CPR), .CE_n(CER_n), .CLR(CLRR), .F(FR));
    am2950_flag u_fs (.CP(CPS), .CE_n(CES_n), .CLR(CLRS), .F(FS));
endmodule
