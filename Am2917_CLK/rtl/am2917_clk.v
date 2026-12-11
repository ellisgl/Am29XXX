`default_nettype none
// Am2917_CLK: the Am2917 (../Am2917/rtl/am2917.v) with its receiver latches as
// flip-flops on DRCP, loaded while RLE is LOW (am2905_clk_receiver_register).
// One clock, no latches.
module am2917_clk (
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
    am2905_clk_receiver_register u_rcv (.DRCP(DRCP), .RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2905_receiver_output u_out (.OE_n(OE_n), .Q(q), .R(R), .R_oe(R_oe));
    am2906_parity u_par (.BE_n(BE_n), .I(A), .Q(q), .ODD(ODD));
endmodule
