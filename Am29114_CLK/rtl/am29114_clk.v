`default_nettype none
// Am29114_CLK: the Am29114 real-time interrupt controller with its
// pulse-catching interrupt latches replaced by a register (fully synchronous).
// Everything else is the Am29114 core (../../Am29114/rtl/am29114_core.v).
//
// Source: the 1986 advance information (docs/Am29114_datasheet.pdf). It has
// no logic diagrams; docs/datasheet-notes.md lists the readings this RTL
// makes. Active-LOW pins end in _n. D is split into D_in / D_out / D_oe; V is
// always the vector register and V_oe its three-state enable. MINTR_n is
// open collector on the chip and a plain output here. Every register loads on
// the rising CP edge, the interrupt latches included
// (rtl/am29114_clk_intr_latches.v).
module am29114_clk (
    input  wire       CP,
    input  wire [7:0] INT_n,
    input  wire       IM,
    input  wire [3:0] I,
    input  wire       IEN_n,
    input  wire       CS_n,
    input  wire       MINTA_n,
    input  wire       CASIN1,
    input  wire       CASIN2,
    input  wire       RESET,
    input  wire       PD,
    input  wire [7:0] D_in,
    output wire [7:0] D_out,
    output wire       D_oe,
    output wire [2:0] V,
    output wire       V_oe,
    output wire       VEN_n,
    output wire       MINTR_n,
    output wire       CASOUT1,
    output wire       CASOUT2
);
    wire [7:0] req, ir;
    am29114_clk_intr_latches u_lat (.CP(CP), .IM(IM), .RESET(RESET), .INT_n(INT_n), .IR(ir),
                                   .REQ(req));
    am29114_core u_core (.CP(CP), .REQ(req), .IR(ir), .IM(IM), .I(I), .IEN_n(IEN_n),
                         .CS_n(CS_n), .MINTA_n(MINTA_n), .CASIN1(CASIN1), .CASIN2(CASIN2),
                         .RESET(RESET), .PD(PD), .D_in(D_in), .D_out(D_out), .D_oe(D_oe),
                         .V(V), .V_oe(V_oe), .VEN_n(VEN_n), .MINTR_n(MINTR_n),
                         .CASOUT1(CASOUT1), .CASOUT2(CASOUT2));
endmodule
