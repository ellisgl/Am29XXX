`default_nettype none
// Am29112 8-bit slice interruptible microprogram sequencer (AMD 1985
// databook, docs/Am29112_1985-databook.pdf). Readings of points the
// datasheet leaves open are in docs/datasheet-notes.md.
//
// Pins that are three-state or bidirectional on the original are split:
//   Y_out/Y_oe/Y_in  microprogram address. Y_oe is LOW while HOLD is HIGH
//                    and in the cycle that takes an interrupt vector; the
//                    incrementer then reads Y_in (the vector) instead.
//   D_in/D_out/D_oe  D port; D_oe is HIGH only for POP.C with PASS.
//   ACIO, PCIO, CIO  cascade lines driven by the least significant slice
//                    (LSS HIGH): adder carry, PC incrementer carry, and
//                    "lower counter is zero". The MSS reads them.
//   CZIO             driven by the most significant slice: the zero status
//                    of the counter the instruction tests. The LSS reads it.
//                    A lone chip (LSS HIGH) reads CZIO_in for the upper
//                    counter and for the extended mode.
// The submodules are the blocks of Figure 3: condition logic, instruction
// PLA, command register, counter, DWIDTH, A multiplexer, adder, INTVECT,
// C multiplexer, incrementer, PC, INTRTN, interrupt logic, stack
// multiplexer, stack pointer and the 33 x 8 stack.
//
// All state changes on the rising edge of CP. RST is sampled on that edge;
// while it is HIGH the next address is zero.
module am29112 (
    input  wire       CP,
    input  wire       RST,
    input  wire [4:0] I,
    input  wire [1:0] MODE,        // I6, I5
    input  wire       CC_n,
    input  wire       CCEN,
    input  wire       POL,
    input  wire [3:0] M,
    input  wire       HOLD,
    input  wire       UINTR_n,
    input  wire       MINTR_n,
    input  wire       INTD,
    output wire       MINTA_n,
    output wire       STKERR,
    input  wire       LSS,
    input  wire [7:0] D_in,
    output wire [7:0] D_out,
    output wire       D_oe,
    input  wire [7:0] Y_in,
    output wire [7:0] Y_out,
    output wire       Y_oe,
    input  wire       ACIO_in,
    output wire       ACIO_out,
    output wire       ACIO_oe,
    input  wire       PCIO_in,
    output wire       PCIO_out,
    output wire       PCIO_oe,
    input  wire       CIO_in,
    output wire       CIO_out,
    output wire       CIO_oe,
    input  wire       CZIO_in,
    output wire       CZIO_out,
    output wire       CZIO_oe
);
    wire       pass, run, vec, uint, ireset, push_pend;
    wire       ext = (MODE == 2'b01);
    wire [2:0] cr, ysel;
    wire [3:0] dw;
    wire [5:0] sp, waddr;
    wire [7:0] pc, cnt, intvect, intrtn, tos, disp, add_a, add_b, sum, mw, cmux, inc, push_v, st_din;
    wire       sel_up, dec_req, rel, rel_neg, ld_lo, ld_up, ld_tos_cnt, ld_dw_d, ld_dw_tos;
    wire       ld_cr, ld_intv, en_int, dis_int, int_reset, d_out_en, i_pop, i_push, i_sp_clr;
    wire       zero_sel, st_pop, st_push, st_sp_clr;

    wire [6:0] space  = 7'd33 - {1'b0, sp};
    wire       enough = space >= {1'b0, D_in[5:0]};

    am29112_condition u_cond (.CC_n(CC_n), .CCEN(CCEN), .POL(POL), .PASS(pass));

    am29112_pla u_pla (.I(I), .PASS(pass), .ZERO_SEL(zero_sel), .ENOUGH(enough),
                       .SP_EMPTY(sp == 6'd0), .PUSH_PC(pc), .CNT(cnt), .DW(dw), .D(D_in),
                       .YSEL(ysel), .SEL_UP(sel_up), .DEC_REQ(dec_req), .REL(rel),
                       .REL_NEG(rel_neg), .LD_LO(ld_lo), .LD_UP(ld_up), .LD_TOS_CNT(ld_tos_cnt),
                       .LD_DW_D(ld_dw_d), .LD_DW_TOS(ld_dw_tos), .LD_CR(ld_cr), .LD_INTV(ld_intv),
                       .EN_INT(en_int), .DIS_INT(dis_int), .INT_RESET(int_reset),
                       .D_OUT_EN(d_out_en), .POP(i_pop), .PUSH(i_push), .SP_CLR(i_sp_clr),
                       .PUSH_V(push_v));

    // The instruction executes unless RST, an unmaskable interrupt or forced
    // continue (MODE = 1x).
    assign run = ~RST & ~uint & ~MODE[1];

    am29112_interrupt_logic u_int (.CP(CP), .RST(RST), .RUN(run), .MINTR_n(MINTR_n),
                                   .UINTR_n(UINTR_n), .INTD(INTD), .CR0(cr[0]), .CR2(cr[2]), .SP(sp),
                                   .EN_INT(en_int), .DIS_INT(dis_int), .INT_RESET(int_reset),
                                   .MINTA_n(MINTA_n), .VEC(vec), .UINT(uint), .IRESET(ireset),
                                   .PUSH_PEND(push_pend));

    am29112_command_register u_cr (.CP(CP), .RESET(RST || ireset), .LSS(LSS),
                                   .LOAD(run & ld_cr), .D(D_in[2:0]), .CR(cr));

    am29112_counter u_cnt (.CP(CP), .LSS(LSS), .EXT(ext), .RUN(run), .SEL_UP(sel_up),
                           .DEC_REQ(dec_req), .LD_LO(ld_lo), .LD_UP(ld_up), .LD_TOS(ld_tos_cnt),
                           .D(D_in), .TOS(tos), .CIO_in(CIO_in), .CZIO_in(CZIO_in), .CNT(cnt),
                           .ZERO_SEL(zero_sel), .CIO_out(CIO_out), .CZIO_out(CZIO_out));

    am29112_dwidth u_dw (.CP(CP), .LD_D(run & ld_dw_d), .LD_TOS(run & ld_dw_tos), .D(D_in),
                         .TOS(tos[3:0]), .NEG(rel_neg), .DW(dw), .DISP(disp));

    am29112_amux u_amux (.REL(rel), .MW_EN(cr[1]), .PC(pc), .D(D_in), .DISP(disp), .M(M),
                         .A(add_a), .B(add_b), .MW(mw));

    am29112_adder u_add (.LSS(LSS), .A(add_a), .B(add_b), .ACIO_in(ACIO_in), .SUM(sum),
                         .ACIO_out(ACIO_out));

    am29112_register u_intvect (.CP(CP), .LOAD(run & ld_intv), .D(D_in), .Q(intvect));

    am29112_cmux u_cmux (.RST(RST), .UINT(uint), .RUN(run), .YSEL(ysel), .PC(pc), .D(D_in),
                         .TOS(tos), .SUM(sum), .MW(mw), .INTVECT(intvect), .Y(cmux));

    am29112_incrementer u_inc (.LSS(LSS), .HOLD(HOLD), .VEC(vec), .CMUX(cmux), .Y_in(Y_in),
                               .PCIO_in(PCIO_in), .INC(inc), .PCIO_out(PCIO_out));

    am29112_register u_pc (.CP(CP), .LOAD(1'b1), .D(inc), .Q(pc));

    am29112_register u_intrtn (.CP(CP), .LOAD(1'b1), .D(cmux), .Q(intrtn));

    am29112_stack_mux u_smux (.PUSH_PEND(push_pend), .RUN(run), .POP(i_pop), .PUSH(i_push),
                              .SP_CLR(i_sp_clr), .PUSH_V(push_v), .INTRTN(intrtn),
                              .ST_POP(st_pop), .ST_PUSH(st_push), .ST_SP_CLR(st_sp_clr),
                              .ST_DIN(st_din));

    am29112_stack_pointer u_sp (.CP(CP), .RST(RST), .SP_CLR(st_sp_clr), .POP(st_pop),
                                .PUSH(st_push), .SP(sp), .WADDR(waddr), .STKERR(STKERR));

    am29112_stack u_stack (.CP(CP), .WE(st_push && !RST), .WADDR(waddr), .DIN(st_din),
                           .SP(sp), .TOS(tos));

    // ------------------------------------------------------------ pins
    assign Y_out    = cmux;
    assign Y_oe     = ~HOLD & ~vec;
    assign D_out    = tos;
    assign D_oe     = run & d_out_en;

    assign ACIO_oe  = LSS;
    assign PCIO_oe  = LSS;
    assign CIO_oe   = LSS;
    assign CZIO_oe  = ~LSS;
endmodule
