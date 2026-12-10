`default_nettype none
// Am29112 instruction PLA: the instruction list and flow diagrams
// (pp. 6-8 to 6-12) as control lines for the other blocks. The datasheet
// readings are in docs/datasheet-notes.md.
module am29112_pla (
    input  wire [4:0] I,
    input  wire       PASS,
    input  wire       ZERO_SEL,     // the tested counter is zero
    input  wire       ENOUGH,       // TSTSP: enough free stack words
    input  wire       SP_EMPTY,
    input  wire [7:0] PUSH_PC,      // PC, the default push value
    input  wire [7:0] CNT,
    input  wire [3:0] DW,
    input  wire [7:0] D,
    output reg  [2:0] YSEL,         // C multiplexer: 0 PC, 1 D, 2 TOS, 3 adder, 4 multiway, 5 zero
    output reg        SEL_UP,       // the instruction tests the upper counter
    output reg        DEC_REQ,
    output reg        REL,          // PC-relative branch: adder takes PC + displacement
    output reg        REL_NEG,
    output reg        LD_LO,
    output reg        LD_UP,
    output reg        LD_TOS_CNT,   // counter loads from the stack (else D)
    output reg        LD_DW_D,
    output reg        LD_DW_TOS,
    output reg        LD_CR,
    output reg        LD_INTV,
    output reg        EN_INT,
    output reg        DIS_INT,
    output reg        INT_RESET,
    output reg        D_OUT_EN,
    output reg        POP,
    output reg        PUSH,
    output reg        SP_CLR,
    output reg  [7:0] PUSH_V
);
    localparam Y_PC = 3'd0, Y_D = 3'd1, Y_TOS = 3'd2, Y_SUM = 3'd3, Y_MW = 3'd4,
               Y_ZERO = 3'd5;

    always @* begin
        YSEL = Y_PC; SEL_UP = 1'b0; DEC_REQ = 1'b0; REL = 1'b0; REL_NEG = 1'b0;
        LD_LO = 1'b0; LD_UP = 1'b0; LD_TOS_CNT = 1'b0; LD_DW_D = 1'b0; LD_DW_TOS = 1'b0;
        LD_CR = 1'b0; LD_INTV = 1'b0; EN_INT = 1'b0; DIS_INT = 1'b0; INT_RESET = 1'b0;
        D_OUT_EN = 1'b0; POP = 1'b0; PUSH = 1'b0; SP_CLR = 1'b0; PUSH_V = PUSH_PC;
        case (I)
            5'd0:  begin YSEL = Y_ZERO; SP_CLR = 1'b1; INT_RESET = 1'b1; end      // JZ
            5'd1:  if (PASS) begin PUSH = 1'b1; PUSH_V = D; end             // PUSHD
                   else LD_CR = 1'b1;                                              // LDCMD
            5'd2:  begin POP = 1'b1; D_OUT_EN = PASS; end                        // POP
            5'd3:  if (PASS) YSEL = Y_D;                                           // CJD
            5'd4:  if (PASS) begin YSEL = Y_D; PUSH = 1'b1; end                  // CJSD
            5'd5:  if (PASS) YSEL = Y_MW;                                          // CJMW
            5'd6:  if (PASS) begin YSEL = Y_MW; PUSH = 1'b1; end                 // CJSMW
            5'd7:  if (PASS) begin YSEL = Y_TOS; POP = 1'b1; end                 // CRTN
            5'd8:  begin PUSH = 1'b1; LD_LO = PASS; end                          // PUSHPL
            5'd9:  begin LD_LO = 1'b1; PUSH = PASS; PUSH_V = CNT; end          // LDLC
            5'd10: begin POP = 1'b1; LD_LO = 1'b1; LD_TOS_CNT = 1'b1; end        // POPLC
            5'd11: if (PASS) SP_CLR = 1'b1; else LD_INTV = 1'b1;                 // RSTSP/LDINTV
            5'd12: begin                                                           // RFCT
                       SEL_UP = PASS; DEC_REQ = 1'b1;
                       if (ZERO_SEL) POP = 1'b1; else YSEL = Y_TOS;
                   end
            5'd13: begin                                                           // RPCT
                       SEL_UP = PASS; DEC_REQ = 1'b1;
                       if (!ZERO_SEL) YSEL = Y_D;
                   end
            5'd14: if (PASS) POP = 1'b1; else YSEL = Y_TOS;                      // LOOP
            5'd15: if (PASS) EN_INT = 1'b1; else DIS_INT = 1'b1;                   // ENINT/DISINT
            5'd16, 5'd17: begin                                                    // TWBL/TWBU
                       SEL_UP = I[0]; DEC_REQ = 1'b1;
                       if (PASS)           POP = 1'b1;
                       else if (!ZERO_SEL) YSEL = Y_TOS;
                       else begin YSEL = Y_D; POP = 1'b1; end
                   end
            5'd18: if (PASS) begin                                                 // TSTSP
                       if (!ENOUGH) begin YSEL = Y_TOS; POP = 1'b1; end
                   end else if (!SP_EMPTY) YSEL = Y_D;                            // TSTMT
            5'd19: begin POP = 1'b1; YSEL = PASS ? Y_D : Y_TOS; end              // CJDF
            5'd20: begin POP = 1'b1; PUSH = 1'b1; YSEL = PASS ? Y_D : Y_TOS; end // CJSDF
            5'd21: if (PASS) YSEL = Y_SUM;                                         // CJMWR
            5'd22: if (PASS) begin YSEL = Y_SUM; PUSH = 1'b1; end                // CJSMWR
            5'd23: if (PASS) begin YSEL = Y_D; POP = 1'b1; end                   // CJPP
            5'd24: begin PUSH = 1'b1; LD_UP = PASS; end                          // PUSHPU
            5'd25: begin LD_UP = 1'b1; PUSH = PASS; PUSH_V = CNT; end          // LDUC
            5'd26: begin                                                           // POPUC/POPDW
                       POP = 1'b1;
                       if (PASS) begin LD_UP = 1'b1; LD_TOS_CNT = 1'b1; end
                       else LD_DW_TOS = 1'b1;
                   end
            5'd27: begin LD_DW_D = 1'b1; PUSH = PASS; PUSH_V = {4'h0, DW}; end   // LDDW
            default: begin                                                         // 28-31 relative
                       REL = 1'b1; REL_NEG = I[0];
                       if (PASS) begin YSEL = Y_SUM; PUSH = I[1]; end
                   end
        endcase
    end
endmodule
