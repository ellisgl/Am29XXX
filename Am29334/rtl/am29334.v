`default_nettype none
// Am29334 four-port dual-access register file, 64 x 18 (AMD 1988 Am29C300 /
// 29300 data book; docs/Am29334_1988-databook.pdf).
//
// The submodules are the blocks of the block diagram: per side, the write
// enable gates, the address multiplexer and the output latch, around the
// dual-access RAM. The chip has no clock, so neither has this replica: the
// RAM writes while its enables are active and the output latches are
// transparent while LE is HIGH, as on the original. ../Am29334_CLK is the
// clocked version for synchronous FPGA designs.
//
// The Y outputs are three-state, split into Y and Y_oe.
module am29334 (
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

    am29334_ram u_ram (.ADDR_A(addr_a), .ADDR_B(addr_b), .BE_A(be_a), .BE_B(be_b),
                       .DA(DA), .DB(DB), .QA(qa), .QB(qb));

    am29334_latch u_la (.LE(LEA), .D(qa), .Q(YA));
    am29334_latch u_lb (.LE(LEB), .D(qb), .Q(YB));

    assign YA_oe = !OEA_n;
    assign YB_oe = !OEB_n;
endmodule
