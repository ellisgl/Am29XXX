`default_nettype none
// Am2916A quad three-state bus transceiver with parity, 1985 data book:
// the Am2906 (../Am2906/rtl) with a three-state bus driver (am2915_bus_driver)
// instead of open collector. The bus is BUS_in / BUS_out / BUS_oe. The
// receiver latches are level sensitive; ../Am2916_CLK is the clocked part.
module am2916 (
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
    am2905_receiver_latch u_rcv (.RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2906_parity u_par (.BE_n(BE_n), .I(i), .Q(q), .ODD(ODD));
    assign R = ~q;
endmodule
