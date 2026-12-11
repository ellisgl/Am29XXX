`default_nettype none
// Am2914_CLK: the Am2914 vectored priority interrupt controller with its
// pulse-catching interrupt latches replaced by flip-flops (fully synchronous).
// Everything else is the Am2914 core (../../Am2914/rtl/am2914_core.v).
//
// Sources: the 1985 datasheet, and the 1983 "Am2914 Priority Interrupt
// Encoder Detailed Logic Description" (gate-level figures and the control
// signal truth table). Active-LOW pins end in _n. M and S are split into
// _in / _out / _oe; V is always the vector and V_oe its three-state enable.
// IR_n, RD_n, PD, GAS_n, GS_n and SO_n are open-collector on the chip and
// are plain outputs here. Every flip-flop loads on the rising CP edge; the
// interrupt latches are flip-flops here (see am2914_clk_intr_latches.v).
module am2914_clk (
    input  wire       CP,
    input  wire [7:0] P_n,
    input  wire       LB,
    input  wire [3:0] I,
    input  wire       IE_n,
    input  wire [7:0] M_in,
    output wire [7:0] M_out,
    output wire       M_oe,
    input  wire [2:0] S_in,
    output wire [2:0] S_out,
    output wire       S_oe,
    output wire [2:0] V,
    output wire       V_oe,
    output wire       IR_n,
    output wire       PD,
    output wire       RD_n,
    input  wire       ID_n,
    output wire       GAS_n,
    input  wire       GAR_n,
    input  wire       GE_n,
    output wire       GS_n,
    output wire       SO_n
);
    wire [7:0] inr, clr;
    am2914_clk_intr_latches u_lat (.CP(CP), .LB(LB), .P_n(P_n), .CLR(clr), .INR(inr));
    am2914_core u_core (.CP(CP), .INR(inr), .CLR(clr), .I(I), .IE_n(IE_n), .M_in(M_in),
                        .M_out(M_out), .M_oe(M_oe), .S_in(S_in), .S_out(S_out), .S_oe(S_oe),
                        .V(V), .V_oe(V_oe), .IR_n(IR_n), .PD(PD), .RD_n(RD_n), .ID_n(ID_n),
                        .GAS_n(GAS_n), .GAR_n(GAR_n), .GE_n(GE_n), .GS_n(GS_n), .SO_n(SO_n));
endmodule
