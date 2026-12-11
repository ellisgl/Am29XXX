`default_nettype none
// Am2916_CLK: the Am2916 (../Am2916/rtl/am2916.v) with its receiver latches as
// flip-flops on DRCP, loaded while RLE is LOW (am2905_clk_receiver_register).
// One clock, no latches.
module am2916_clk (
    input  wire       DRCP,
    input  wire       S,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       BE_n,
    input  wire       RLE_n,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_out,
    output wire       BUS_oe,
    output wire [3:0] R,
    output wire       ODD
);
    wire [3:0] i, d, q, bus;
    am2905_driver_register u_drv (.DRCP(DRCP), .S(S), .A(A), .B(B), .I(i), .D(d));
    am2915_bus_driver u_bus (.BE_n(BE_n), .D(d), .BUS_in(BUS_in), .BUS_out(BUS_out),
                            .BUS_oe(BUS_oe), .BUS(bus));
    am2905_clk_receiver_register u_rcv (.DRCP(DRCP), .RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2906_parity u_par (.BE_n(BE_n), .I(i), .Q(q), .ODD(ODD));
    assign R = ~q;
endmodule
