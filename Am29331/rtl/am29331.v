`default_nettype none
// Am29331 16-bit microprogram sequencer (AMD 1988 data book, pp. 3-1..3-35).
// One submodule per block of Figure 1 (detailed block diagram).
// Bidirectional pins are split into _in (the pin), _out and _oe. In slave
// mode all outputs but ERROR are inputs; ERROR compares them.
module am29331 (
    input  wire        CP,
    input  wire        RST_n,
    input  wire [5:0]  I,
    input  wire [3:0]  S,
    input  wire [11:0] T,
    input  wire [15:0] M,          // M[4k+3:4k] = multiway set Mk
    input  wire [15:0] A,
    input  wire [15:0] D_in,
    output wire [15:0] D_out,
    output wire        D_oe,
    input  wire [15:0] Y_in,
    output wire [15:0] Y_out,
    output wire        Y_oe,
    input  wire        CIN_n,
    input  wire        FC,
    input  wire        INTR,
    input  wire        INTEN,
    input  wire        INTA_n_in,
    output wire        INTA_n_out,
    output wire        INTA_n_oe,
    input  wire        HOLD,
    input  wire        OED,
    input  wire        SLAVE,
    input  wire        AFULL_in,
    output wire        AFULL_out,
    output wire        AFULL_oe,
    input  wire        EQUAL_in,
    output wire        EQUAL_out,
    output wire        EQUAL_oe,
    output wire        ERROR
);
    wire rst = !RST_n;
    wire run = !HOLD;               // state changes only outside hold
    wire go  = run && RST_n;

    wire [3:0]  tl;
    wire        test, c_is_1, int_acc, int_push, d_tos, comp_en;
    wire [2:0]  ysel, csel;
    wire [1:0]  psel;
    wire        push, pop, tos_c, reset_sp, comp_set, comp_clr;
    /* verilator lint_off UNUSEDSIGNAL */
    wire [15:0] ar;                 // read by the testbench
    /* verilator lint_on UNUSEDSIGNAL */
    wire [15:0] inc, dm, tos, addr, next, irar, cnt, cnt_next, pushv, r;
    wire [5:0]  sp;

    am29331_test_logic    u_test_logic (.T(T[11:8]), .TL(tl));
    am29331_test_mux      u_test_mux (.S(S), .T(T), .TL(tl), .TEST(test));
    am29331_instr_decode  u_decode (.I(I), .FC(FC), .TEST(test), .C_IS_1(c_is_1), .YSEL(ysel),
                                    .PUSH(push), .POP(pop), .PSEL(psel), .CSEL(csel), .TOS_C(tos_c),
                                    .RESET_SP(reset_sp), .COMP_SET(comp_set), .COMP_CLR(comp_clr),
                                    .D_TOS(d_tos));
    am29331_multiway_mux  u_multiway (.D(D_in), .M(M), .DM(dm));
    am29331_address_mux   u_address_mux (.YSEL(ysel), .RST(rst), .INC(inc), .D(D_in), .A(A),
                                         .DM(dm), .TOS(tos), .Y(addr));
    am29331_interrupt_logic u_int (.CP(CP), .EN(run), .RST(rst), .HOLD(HOLD), .INTR(INTR),
                                   .INTEN(INTEN), .INT(int_acc), .INT_PUSH(int_push));
    am29331_interrupt_mux u_int_mux (.INT(int_acc), .ADDR(addr), .Y_BUS(Y_in), .NEXT(next));
    am29331_int_ret_addr_reg u_irar (.CP(CP), .EN(run), .RST(rst), .D(addr), .Q(irar));
    am29331_address_register u_ar (.CP(CP), .EN(run), .CIN_n(CIN_n), .D(next), .AR(ar), .INC(inc));
    am29331_counter_mux   u_counter_mux (.CSEL(csel), .C(cnt), .D(D_in), .A(A), .TOS(tos), .CN(cnt_next));
    am29331_counter       u_counter (.CP(CP), .EN(go), .D(cnt_next), .C(cnt), .C_IS_1(c_is_1));
    am29331_stack_mux     u_stack_mux (.INT_PUSH(int_push), .PSEL(psel), .IRAR(irar), .INC(inc),
                                       .D(D_in), .C(cnt), .V(pushv));
    am29331_sp            u_sp (.CP(CP), .EN(run), .CLR(rst || reset_sp), .PUSH(push || int_push),
                                .POP(pop), .SP(sp), .AFULL(AFULL_out));
    am29331_stack         u_stack (.CP(CP), .EN(go), .SP(sp[4:0]), .PUSH(push || int_push), .POP(pop),
                                   .TOS_C(tos_c), .V(pushv), .C(cnt), .TOS(tos));
    am29331_dbus_mux      u_dbus_mux (.D_TOS(d_tos && RST_n), .SP(sp), .TOS(tos), .DOUT(D_out));
    am29331_comp_reg      u_comp_reg (.CP(CP), .EN(run), .RST(rst), .SET(comp_set), .CLR(comp_clr),
                                      .D(D_in), .R(r), .ENABLED(comp_en));
    am29331_comparator    u_comparator (.RST(rst), .ENABLED(comp_en), .ADDR(next), .R(r),
                                        .EQUAL(EQUAL_out));

    // Drivers: off in hold; in slave mode all off. Y is off while an
    // interrupt address comes in; D needs OED and no reset.
    wire en_y = run && !int_acc;
    wire en_d = OED && RST_n && run;
    wire en_c = run;
    assign Y_out      = addr;
    assign INTA_n_out = !int_acc;
    assign Y_oe       = en_y && !SLAVE;
    assign D_oe       = en_d && !SLAVE;
    assign INTA_n_oe  = en_c && !SLAVE;
    assign AFULL_oe   = en_c && !SLAVE;
    assign EQUAL_oe   = en_c && !SLAVE;

    am29331_error_check   u_error (.EN_Y(en_y), .EN_D(en_d), .EN_C(en_c), .Y_OWN(addr), .Y_PIN(Y_in),
                                   .D_OWN(D_out), .D_PIN(D_in),
                                   .C_OWN({INTA_n_out, AFULL_out, EQUAL_out}),
                                   .C_PIN({INTA_n_in, AFULL_in, EQUAL_in}), .ERROR(ERROR));
endmodule
