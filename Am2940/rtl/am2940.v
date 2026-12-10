`default_nettype none
// Am2940 eight-bit DMA address generator slice (AMD 1985 Bipolar
// Microprocessor Logic and Interface databook, pp. 5-268..5-278;
// docs/Am2940_1985-databook.pdf).
//
// The DATA pins are split into D_in, D_out and D_oe (HIGH = driving), and the
// ADDRESS pins into A and A_oe. DONE is open collector: DONE_out LOW pulls the
// line LOW, HIGH lets it go; tie the DONE lines of a cascade together as a
// wired-AND.
//
// Carries are active LOW, as on the pins. ACO_n is LOW when ACI_n is LOW and
// the address counter sits at its terminal count (FF counting up, 00 counting
// down); WCO_n likewise for the word counter (00 in mode 0, FF in modes 1
// and 3, never in mode 2 where the word counter holds). Cascade by wiring
// ACO_n -> ACI_n and WCO_n -> WCI_n. Tie ACI_n and WCI_n of the least
// significant slice LOW to count on every ENABLE COUNTERS cycle.
//
// The submodules are the blocks of the block diagram: instruction decoder,
// control register, address and word count registers, address and word
// counters (each with its input multiplexer), transfer complete circuitry
// and data multiplexer. The Am2942 (../Am2942) uses the same blocks.
//
// Everything changes on the rising edge of CP, as on the original. There is
// no reset.
module am2940 (
    input  wire       CP,
    input  wire [2:0] I,
    input  wire [7:0] D_in,
    output wire [7:0] D_out,
    output wire       D_oe,
    output wire [7:0] A,
    output wire       A_oe,
    input  wire       OEA_n,
    input  wire       ACI_n,
    output wire       ACO_n,
    input  wire       WCI_n,
    output wire       WCO_n,
    output wire       DONE_out
);
    wire       wr_cr, ld_addr, ld_wcnt, rein, cnt;
    wire [1:0] ysel;

    am2940_decoder u_dec (.I(I), .WR_CR(wr_cr), .LD_ADDR(ld_addr), .LD_WCNT(ld_wcnt),
                          .REIN(rein), .CNT(cnt), .YSEL(ysel), .D_OE(D_oe));

    wire [2:0] cr;
    wire [7:0] ac, ar, wc, wcr;

    am2940_control_register u_cr (.CP(CP), .LOAD(wr_cr), .D(D_in[2:0]), .CR(cr));
    am2940_register u_ar  (.CP(CP), .LOAD(ld_addr), .D(D_in), .Q(ar));
    am2940_register u_wcr (.CP(CP), .LOAD(ld_wcnt), .D(D_in), .Q(wcr));

    am2940_address_counter u_ac (.CP(CP), .LD_D(ld_addr), .LD_AR(rein), .CNT(cnt),
                                 .DOWN(cr[2]), .D(D_in), .AR(ar), .ACI_n(ACI_n),
                                 .AC(ac), .ACO_n(ACO_n));

    am2940_word_counter u_wc (.CP(CP), .LD_D(ld_wcnt), .LD_WCR(rein), .CNT(cnt),
                              .MODE(cr[1:0]), .D(D_in), .WCR(wcr), .WCI_n(WCI_n),
                              .WC(wc), .WCO_n(WCO_n));

    am2940_transfer_complete u_done (.MODE(cr[1:0]), .WCI_n(WCI_n), .WC(wc), .WCR(wcr),
                                     .AC(ac), .DONE_out(DONE_out));

    am2940_data_mux u_dmux (.YSEL(ysel), .CR(cr), .WC(wc), .AC(ac), .Y(D_out));

    assign A    = ac;
    assign A_oe = !OEA_n;
endmodule
