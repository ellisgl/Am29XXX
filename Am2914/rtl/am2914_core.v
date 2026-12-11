`default_nettype none
// Am2914 without its interrupt latches and register (shared with Am2914_CLK).
module am2914_core (
    input  wire       CP,
    input  wire [7:0] INR,          // interrupt register
    output wire [7:0] CLR,          // per-interrupt clears to the latches/register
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
    wire [2:0] abc, x;
    wire [1:0] fg, lm, jk, de, nr;
    wire       oe_s_n, s, h, pass_all, vce, det, pass;
    wire [7:0] mk;

    am2914_decode u_dec (.IE_n(IE_n), .I(I), .PASS_ALL(pass_all), .VCE(vce), .ABC(abc),
                         .OE_M(M_oe), .FG(fg), .OE_S_n(oe_s_n), .LM(lm), .JK(jk), .DE(de),
                         .NR(nr), .S(s), .H(h));

    assign M_out = mk;
    wire [7:0] mb = M_oe ? mk : M_in;            // the M bus as the chip sees it
    am2914_mask_register u_mask (.CP(CP), .ABC(abc), .MB(mb), .MK(mk));

    am2914_priority_encoder u_enc (.INR(INR), .MK(mk), .DET(det), .V(V));

    am2914_clear_control u_clr (.JK(jk), .OE_M(M_oe), .MK(mk), .M_in(M_in), .X(x), .CLR(CLR));

    am2914_vector_hold u_vh (.CP(CP), .NR(nr), .V(V), .PASS_ALL(pass_all), .X(x), .VCE(vce));

    assign S_oe = !oe_s_n && !GS_n;              // read status: only from the lowest group
    wire [2:0] sb = S_oe ? S_out : S_in;
    am2914_status_register u_st (.CP(CP), .FG(fg), .GE_n(GE_n), .SB(sb), .V(V), .ST(S_out),
                                 .PASS(pass));

    am2914_group_enable u_ge (.CP(CP), .LM(lm), .GAR_n(GAR_n), .GE_n(GE_n), .DET(det),
                              .GAS(!GAS_n), .ID_n(ID_n), .GS_n(GS_n));

    am2914_intr_request u_ir (.CP(CP), .ID_n(ID_n), .DET(det), .PASS(pass), .GS_n(GS_n), .S(s),
                              .H(h), .DE(de), .V(V), .PASS_ALL(pass_all), .IR_n(IR_n), .RD_n(RD_n),
                              .PD(PD), .V_oe(V_oe), .GAS_n(GAS_n), .SO_n(SO_n));
endmodule
