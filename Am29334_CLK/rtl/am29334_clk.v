`default_nettype none
// Am29334_CLK: the Am29334 four-port dual-access register file (../Am29334),
// clocked for synchronous FPGA designs. One CLK cycle does what one cycle of
// Figure 2 does on the chip: each side reads the word at its address (the
// read address while WEC is HIGH, the write address while it is LOW) and
// writes the enabled bytes on the rising edge. The RAM is write-through, so
// as on the chip a word being written reads as the new data. The output
// latches become registers loaded on the edge while LE is HIGH.
//
// The write-enable gates and the address multiplexers are the Am29334's
// (../Am29334/rtl).
module am29334_clk (
    input  wire        CLK,
    input  wire [5:0]  ARA,
    input  wire [5:0]  AWA,
    input  wire [5:0]  ARB,
    input  wire [5:0]  AWB,
    input  wire [17:0] DA,
    input  wire [17:0] DB,
    input  wire        WEAC_n,
    input  wire        WEAL_n,
    input  wire        WEAH_n,
    input  wire        WEBC_n,
    input  wire        WEBL_n,
    input  wire        WEBH_n,
    input  wire        LEA,
    input  wire        LEB,
    input  wire        OEA_n,
    input  wire        OEB_n,
    output wire [17:0] YA,
    output wire        YA_oe,
    output wire [17:0] YB,
    output wire        YB_oe
);
    wire [1:0]  be_a, be_b;
    wire [5:0]  addr_a, addr_b;
    wire [17:0] qa, qb;

    am29334_write_enable u_wea (.WEC_n(WEAC_n), .WEL_n(WEAL_n), .WEH_n(WEAH_n), .BE(be_a));
    am29334_write_enable u_web (.WEC_n(WEBC_n), .WEL_n(WEBL_n), .WEH_n(WEBH_n), .BE(be_b));
    am29334_address_mux u_amux (.WEC_n(WEAC_n), .AR(ARA), .AW(AWA), .ADDR(addr_a));
    am29334_address_mux u_bmux (.WEC_n(WEBC_n), .AR(ARB), .AW(AWB), .ADDR(addr_b));

    am29334_clk_ram u_ram (.CLK(CLK), .ADDR_A(addr_a), .ADDR_B(addr_b), .BE_A(be_a), .BE_B(be_b),
                       .DA(DA), .DB(DB), .QA(qa), .QB(qb));

    am29334_clk_register u_la (.CLK(CLK), .LE(LEA), .D(qa), .Q(YA));
    am29334_clk_register u_lb (.CLK(CLK), .LE(LEB), .D(qb), .Q(YB));

    assign YA_oe = !OEA_n;
    assign YB_oe = !OEB_n;
endmodule
