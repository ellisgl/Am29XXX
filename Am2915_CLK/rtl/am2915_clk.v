`default_nettype none
// Am2915_CLK: the Am2915 (../Am2915/rtl/am2915.v) with its receiver latches as
// flip-flops on DRCP, loaded while RLE is LOW (am2905_clk_receiver_register).
// One clock, no latches.
module am2915_clk (
    input  wire       DRCP,
    input  wire       S,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       BE_n,
    input  wire       RLE_n,
    input  wire       OE_n,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_out,
    output wire       BUS_oe,
    output wire [3:0] R,
    output wire       R_oe
);
    wire [3:0] d, q, bus;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [3:0] sel_unused;               // the selected input: used by the Am2906 only
    /* verilator lint_on UNUSEDSIGNAL */
    am2905_driver_register u_drv (.DRCP(DRCP), .S(S), .A(A), .B(B), .I(sel_unused), .D(d));
    am2915_bus_driver u_bus (.BE_n(BE_n), .D(d), .BUS_in(BUS_in), .BUS_out(BUS_out),
                            .BUS_oe(BUS_oe), .BUS(bus));
    am2905_clk_receiver_register u_rcv (.DRCP(DRCP), .RLE_n(RLE_n), .BUS(bus), .Q(q));
    am2905_receiver_output u_out (.OE_n(OE_n), .Q(q), .R(R), .R_oe(R_oe));
endmodule
