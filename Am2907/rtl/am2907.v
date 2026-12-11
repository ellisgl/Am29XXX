`default_nettype none
// Am2907 quad bus transceiver with interface logic, 1985 data book: a one-input
// driver register, the Am2905's bus driver, receiver latches and 3-state
// receiver outputs (../Am2905/rtl), and the Am2906's odd parity
// (../Am2906/rtl). The Am2908 is the same logic with a different receiver
// threshold. The receiver latches are level sensitive; ../Am2907_CLK is the
// clocked part.
module am2907 (
    input  wire       DRCP,
    input  wire [3:0] A,
    input  wire       BE_n,
    input  wire       RLE_n,
    input  wire       OE_n,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_low,
    output wire [3:0] R,
    output wire       R_oe,
    output wire       ODD
);
    wire [3:0] d, q, bus;
    am2907_driver_register u_drv (.DRCP(DRCP), .A(A), .D(d));
    am2905_bus_driver u_bus (.BE_n(BE_n), .D(d), .BUS_in(BUS_in), .BUS_low(BUS_low), .BUS(bus));
    am2905_receiver_latch u_rcv (.RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2905_receiver_output u_out (.OE_n(OE_n), .Q(q), .R(R), .R_oe(R_oe));
    am2906_parity u_par (.BE_n(BE_n), .I(A), .Q(q), .ODD(ODD));
endmodule
