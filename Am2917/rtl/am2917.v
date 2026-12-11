`default_nettype none
// Am2917A quad three-state bus transceiver with interface logic, 1985 data book:
// the Am2907 (../Am2907/rtl) with a three-state bus driver (am2915_bus_driver)
// instead of open collector. The bus is BUS_in / BUS_out / BUS_oe. The
// receiver latches are level sensitive; ../Am2917_CLK is the clocked part.
module am2917 (
    input  wire       DRCP,
    input  wire [3:0] A,
    input  wire       BE_n,
    input  wire       RLE_n,
    input  wire       OE_n,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_out,
    output wire       BUS_oe,
    output wire [3:0] R,
    output wire       R_oe,
    output wire       ODD
);
    wire [3:0] d, q, bus;
    am2907_driver_register u_drv (.DRCP(DRCP), .A(A), .D(d));
    am2915_bus_driver u_bus (.BE_n(BE_n), .D(d), .BUS_in(BUS_in), .BUS_out(BUS_out),
                            .BUS_oe(BUS_oe), .BUS(bus));
    am2905_receiver_latch u_rcv (.RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2905_receiver_output u_out (.OE_n(OE_n), .Q(q), .R(R), .R_oe(R_oe));
    am2906_parity u_par (.BE_n(BE_n), .I(A), .Q(q), .ODD(ODD));
endmodule
