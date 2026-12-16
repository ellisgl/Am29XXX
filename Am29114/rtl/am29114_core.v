`default_nettype none
// Am29114 everything except the interrupt latches (Am29114_CLK reuses it).
module am29114_core (
    input  wire       CP,
    input  wire [7:0] REQ,
    output wire [7:0] IR,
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
    wire       mclr, chsr, ccir, det, any_now, any, ci1, pass, ack;
    wire [1:0] mk_op, is_op, ir_op, rd_sel;
    wire [2:0] vec, svc;
    wire [7:0] mk, is, hs;
    wire       clr_all = RESET || mclr;
    wire       rd_oe;
    // RESET HIGH turns the D driver off (1987 Rev C sheet: "RESET Enable D0-7"
    // and "RESET Disable D0-7" times, and RESET drawn into the decode).
    assign D_oe = rd_oe && !RESET;

    am29114_decode u_dec (.IEN_n(IEN_n), .CS_n(CS_n), .I(I), .MCLR(mclr), .CHSR(chsr),
                          .CCIR(ccir), .MK_OP(mk_op), .IS_OP(is_op), .IR_OP(ir_op), .D_oe(rd_oe),
                          .RD_SEL(rd_sel));
    am29114_intr_register u_ir (.CP(CP), .IM(IM), .REQ(REQ), .CLR_ALL(clr_all), .CCIR(ccir),
                                .HS(hs), .OP(ir_op), .D(D_in), .ACK(ack), .VEC(V), .IR(IR));
    am29114_mask_register u_mk (.CP(CP), .CLR_ALL(clr_all), .OP(mk_op), .D(D_in), .MK(mk));
    am29114_in_service_register u_is (.CP(CP), .CLR_ALL(clr_all), .CHSR(chsr), .HS(hs),
                                      .ACK(ack), .VEC(V), .OP(is_op), .D(D_in), .IS(is));
    am29114_dbus_mux u_dmux (.SEL(rd_sel), .MK(mk), .IS(is), .IR(IR), .D_out(D_out));
    am29114_request_encoder u_pe (.IR(IR), .MK(mk), .DET(det), .V(vec));
    am29114_output_register u_out (.CP(CP), .V(vec), .OUT(V));
    am29114_service_encoder u_se (.CP(CP), .IS(is), .PD(PD), .CASIN1(CASIN1),
                                  .ANY_NOW(any_now), .ANY(any), .S(svc), .CI1(ci1), .HS(hs));
    am29114_comparator u_cmp (.DET(det), .V(vec), .ANY(any), .S(svc), .PASS(pass));
    am29114_vector_enable u_ven (.CP(CP), .DET(det), .CASIN2(CASIN2), .VEN_n(VEN_n));
    am29114_cascade_logic u_cas (.PASS(pass), .MINTA_n(MINTA_n), .CI1(ci1), .CASIN1(CASIN1),
                                 .CASIN2(CASIN2), .ANY_NOW(any_now), .DET(det), .VEN_n(VEN_n),
                                 .MINTR_n(MINTR_n), .CASOUT1(CASOUT1), .CASOUT2(CASOUT2),
                                 .V_oe(V_oe), .ACK(ack));
endmodule
