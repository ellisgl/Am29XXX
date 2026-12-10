`default_nettype none
// Am2932 four-bit program control unit / push-pop stack (AMD 1985 Bipolar
// Microprocessor Logic and Interface databook, pp. 5-257..5-267;
// docs/Am2932_1985-databook.pdf).
//
// The Am2932 is the 20-pin member of the Am2930 family: same adder, PC
// incrementer, 17 x 4 stack and auxiliary register, 16 instructions, and no
// CC, IEN, RE, OE, G, P or EMPTY pins. Each Am2932 instruction (Table I) is
// exactly an Am2930 instruction with CC LOW (condition met), IEN LOW, RE HIGH
// and OE LOW, so this is ../Am2930/rtl/am2930.v behind an opcode map.
// tools/am2932_model.py checks the map against the Am2932's own table.
module am2932 (
    input  wire       CP,
    input  wire [3:0] I,
    input  wire [3:0] D,
    input  wire       CN,       // adder carry-in
    input  wire       CI,       // incrementer carry-in
    output wire [3:0] Y,
    output wire       Y_oe,     // LOW only during SUSPEND
    output wire       CN4,      // adder carry-out
    output wire       CI4,      // incrementer carry-out
    output wire       FULL_n
);
    reg [4:0] op;
    always @* begin
        case (I)
            4'd0:  op = 5'd0;    // PRST  RESET           -> Am2930 PRST
            4'd1:  op = 5'd31;   // PSUS  SUSPEND         -> PSUS
            4'd2:  op = 5'd12;   // PSHD  PUSH D          -> PSHD
            4'd3:  op = 5'd13;   // POPS  POP S           -> POPS
            4'd4:  op = 5'd1;    // FPC   FETCH PC        -> FPC
            4'd5:  op = 5'd17;   // JMPD  JUMP D          -> JMPD
            4'd6:  op = 5'd11;   // PSHP  PUSH PC         -> PSHP
            4'd7:  op = 5'd28;   // RTS   RETURN S        -> RTS
            4'd8:  op = 5'd2;    // FR    FETCH R         -> FR
            4'd9:  op = 5'd6;    // FPR   FETCH PC + R    -> FPR
            4'd10: op = 5'd8;    // FPLR  FETCH PC -> R   -> FPLR
            4'd11: op = 5'd16;   // JMPR  JUMP R          -> JMPR
            4'd12: op = 5'd21;   // JPPR  JUMP PC + R     -> JPPR
            4'd13: op = 5'd22;   // JSBR  JSB R           -> JSBR
            4'd14: op = 5'd27;   // JSPR  JSB PC + R      -> JSPR
            default: op = 5'd10; // PLDR  LOAD R          -> PLDR
        endcase
    end

    /* verilator lint_off PINCONNECTEMPTY */
    am2930 u_core (
        .CP(CP), .I(op), .CC_n(1'b0), .IEN_n(1'b0), .RE_n(1'b1), .OE_n(1'b0),
        .D(D), .CN(CN), .CI(CI),
        .Y(Y), .Y_oe(Y_oe), .CN4(CN4), .G_n(), .P_n(), .CI4(CI4),
        .EMPTY_n(), .FULL_n(FULL_n)
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule
