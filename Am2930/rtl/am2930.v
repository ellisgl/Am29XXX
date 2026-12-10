`default_nettype none
// Am2930 four-bit program control unit (AMD 1985 Bipolar Microprocessor Logic
// and Interface databook, pp. 5-245..5-256; docs/Am2930_1985-databook.pdf).
//
// Y is split into Y (the value) and Y_oe (HIGH = driving). Suspend (31, CC
// LOW) and OE_n HIGH turn the pins off; Y still carries the adder output.
//
// Full adder: Y = A + B + Cn, where A and B come from the input multiplexers.
// For instructions that do not add, the datasheet says Cn is inhibited and
// the data passes straight through. Here that is the operand plus zero with
// Cn forced LOW, so G = 0, P = &operand, Cn+4 = 0 (docs/datasheet-notes.md).
//
// Stack: 17 x 4 RAM and a pointer SP that points at the last word written.
// SP = 0 means empty; words live at 1..17. A push writes location SP + 1 and
// increments SP; a pop decrements SP. Both are blocked at the limits, as is
// the RAM write when the stack is full. The top of stack S reads 0 while the
// stack is empty (the datasheet does not say).
//
// The submodules are the blocks of the block diagram: instruction decoder,
// auxiliary register and its input multiplexer, A and B multiplexers, full
// adder, stack multiplexer, stack pointer, 17 x 4 stack, PC multiplexer,
// incrementer and program counter register.
//
// Everything changes on the rising edge of CP, as on the original. There is
// no reset pin; instruction 0 (RESET) clears SP and loads PC with 0 + Ci.
module am2930 (
    input  wire       CP,
    input  wire [4:0] I,
    input  wire       CC_n,     // condition code; LOW = condition met
    input  wire       IEN_n,    // instruction enable
    input  wire       RE_n,     // auxiliary register enable
    input  wire       OE_n,
    input  wire [3:0] D,
    input  wire       CN,       // adder carry-in
    input  wire       CI,       // incrementer carry-in
    output wire [3:0] Y,
    output wire       Y_oe,
    output wire       CN4,      // adder carry-out
    output wire       G_n,      // adder carry generate (active LOW)
    output wire       P_n,      // adder carry propagate (active LOW)
    output wire       CI4,      // incrementer carry-out
    output wire       EMPTY_n,
    output wire       FULL_n
);
    wire [3:0] pc, r, s, a, b, sum, rin, stk_din, x, inc;
    wire [4:0] sp;
    wire [1:0] a_src, r_sel;
    wire       b_d, b_r, add, to_pc, inc_ok, push_pc, push_d, pop, rst_sp, y_off;
    wire       stk_en, r_load, full;
    wire       push = push_pc | push_d;

    am2930_decoder u_dec (.I(I), .CC_n(CC_n), .IEN_n(IEN_n), .RE_n(RE_n),
                          .A_SRC(a_src), .B_D(b_d), .B_R(b_r), .ADD(add), .TO_PC(to_pc),
                          .INC_OK(inc_ok), .PUSH_PC(push_pc), .PUSH_D(push_d), .POP(pop),
                          .RST_SP(rst_sp), .Y_OFF(y_off), .STK_EN(stk_en), .R_LOAD(r_load),
                          .R_SEL(r_sel));

    am2930_r_mux u_rmux (.R_SEL(r_sel), .D(D), .PC(pc), .SUM(sum), .RIN(rin));
    am2930_aux_register u_r (.CP(CP), .LOAD(r_load), .D(rin), .R(r));

    am2930_a_mux u_amux (.A_SRC(a_src), .PC(pc), .R(r), .S(s), .A(a));
    am2930_b_mux u_bmux (.B_D(b_d), .B_R(b_r), .D(D), .R(r), .B(b));
    am2930_adder u_add (.A(a), .B(b), .CIN(add & CN), .SUM(sum), .CN4(CN4), .G_n(G_n), .P_n(P_n));

    am2930_stack_mux u_smux (.PUSH_D(push_d), .D(D), .PC(pc), .DIN(stk_din));
    am2930_stack_pointer u_sp (.CP(CP), .EN(stk_en), .RST(rst_sp), .PUSH(push), .POP(pop),
                               .SP(sp), .FULL(full),
                               .EMPTY_n(EMPTY_n), .FULL_n(FULL_n));
    am2930_stack u_stack (.CP(CP), .WE(stk_en && !rst_sp && push && !full), .SP(sp),
                          .DIN(stk_din), .S(s));

    am2930_pc_mux u_pcmux (.TO_PC(to_pc), .SUM(sum), .PC(pc), .X(x));
    am2930_incrementer u_inc (.X(x), .CI(CI & inc_ok), .INC(inc), .CI4(CI4));
    am2930_pc_register u_pc (.CP(CP), .EN(stk_en), .D(inc), .Q(pc));

    assign Y    = sum;
    assign Y_oe = !OE_n && !y_off;
endmodule
