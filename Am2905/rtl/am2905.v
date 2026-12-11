`default_nettype none
// Am2905 quad two-input OC bus transceiver with 3-state receiver, 1985 data
// book. The open-collector bus is BUS_in (the lines) and BUS_low (lines this
// chip pulls LOW); the receiver outputs are R / R_oe. The receiver latches are
// level sensitive; ../Am2905_CLK is the clocked part.
module am2905 (
    input  wire       DRCP,
    input  wire       S,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       BE_n,
    input  wire       RLE_n,
    input  wire       OE_n,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_low,
    output wire [3:0] R,
    output wire       R_oe
);
    wire [3:0] d, q, bus;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [3:0] sel_unused;               // the selected input: used by the Am2906 only
    /* verilator lint_on UNUSEDSIGNAL */
    am2905_driver_register u_drv (.DRCP(DRCP), .S(S), .A(A), .B(B), .I(sel_unused), .D(d));
    am2905_bus_driver u_bus (.BE_n(BE_n), .D(d), .BUS_in(BUS_in), .BUS_low(BUS_low), .BUS(bus));
    am2905_receiver_latch u_rcv (.RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2905_receiver_output u_out (.OE_n(OE_n), .Q(q), .R(R), .R_oe(R_oe));
endmodule
