`default_nettype none
// Am2942 programmable timer/counter and DMA address generator, an eight-bit
// slice (AMD 1985 Bipolar Microprocessor Logic and Interface databook,
// pp. 5-279..5-290; docs/Am2942_1985-databook.pdf).
//
// The Am2942 is the 22-pin Am2940 with no address pins. The data multiplexer
// output (the address counter, word counter, control register or all ones)
// goes onto the DATA lines whenever OED is LOW, so the DATA pins carry the
// address too. DATA is split into D_in, D_out (the multiplexer output) and
// D_oe (HIGH = driving).
//
// IE_n HIGH disables I0-I2 but not I3. The chip then runs ENABLE COUNTERS:
// the multiplexer shows the address counter when I3 is LOW, the word
// counter when I3 is HIGH. Instructions 8-F also enable the counter they do
// not load (Figure 4).
//
// The block diagram is the Am2940's, so this uses the Am2940 blocks
// (../Am2940/rtl/am2940_*.v) with its own instruction decoder (am2942_decoder).
// Carries, DONE and the control modes are the Am2940's. Carries are active
// LOW. DONE is open collector, so wire-AND it between chips.
module am2942 (
    input  wire       CP,
    input  wire [3:0] I,
    input  wire       IE_n,
    input  wire [7:0] D_in,
    output wire [7:0] D_out,
    output wire       D_oe,
    input  wire       OED_n,
    input  wire       ACI_n,
    output wire       ACO_n,
    input  wire       WCI_n,
    output wire       WCO_n,
    output wire       DONE_out
);
    wire       wr_cr, ld_addr, ld_wcnt, ac_rein, wc_rein, ac_cnt, wc_cnt;
    wire [1:0] ysel;

    am2942_decoder u_dec (.I(I), .IE_n(IE_n), .WR_CR(wr_cr), .LD_ADDR(ld_addr),
                          .LD_WCNT(ld_wcnt), .AC_REIN(ac_rein), .WC_REIN(wc_rein),
                          .AC_CNT(ac_cnt), .WC_CNT(wc_cnt), .YSEL(ysel));

    wire [2:0] cr;
    wire [7:0] ac, ar, wc, wcr;

    am2940_control_register u_cr (.CP(CP), .LOAD(wr_cr), .D(D_in[2:0]), .CR(cr));
    am2940_register u_ar  (.CP(CP), .LOAD(ld_addr), .D(D_in), .Q(ar));
    am2940_register u_wcr (.CP(CP), .LOAD(ld_wcnt), .D(D_in), .Q(wcr));

    am2940_address_counter u_ac (.CP(CP), .LD_D(ld_addr), .LD_AR(ac_rein), .CNT(ac_cnt),
                                 .DOWN(cr[2]), .D(D_in), .AR(ar), .ACI_n(ACI_n),
                                 .AC(ac), .ACO_n(ACO_n));

    am2940_word_counter u_wc (.CP(CP), .LD_D(ld_wcnt), .LD_WCR(wc_rein), .CNT(wc_cnt),
                              .MODE(cr[1:0]), .D(D_in), .WCR(wcr), .WCI_n(WCI_n),
                              .WC(wc), .WCO_n(WCO_n));

    am2940_transfer_complete u_done (.MODE(cr[1:0]), .WCI_n(WCI_n), .WC(wc), .WCR(wcr),
                                     .AC(ac), .DONE_out(DONE_out));

    am2940_data_mux u_dmux (.YSEL(ysel), .CR(cr), .WC(wc), .AC(ac), .Y(D_out));

    assign D_oe = !OED_n;
endmodule
