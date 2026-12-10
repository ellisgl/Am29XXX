`default_nettype none
// Am2930 instruction decoder (instruction table, pp. 5-248..5-250).
// Conditional instructions (16-31) fall back to FETCH PC when CC is HIGH.
module am2930_decoder (
    input  wire [4:0] I,
    input  wire       CC_n,
    input  wire       IEN_n,
    input  wire       RE_n,
    output reg  [1:0] A_SRC,       // 0 zero, 1 PC, 2 R, 3 S
    output reg        B_D,         // B operand D
    output reg        B_R,         // B operand R (else zero)
    output reg        ADD,         // Cn used
    output reg        TO_PC,       // incrementer takes the adder output
    output reg        INC_OK,      // Ci not inhibited
    output reg        PUSH_PC,
    output reg        PUSH_D,
    output reg        POP,
    output reg        RST_SP,
    output reg        Y_OFF,       // SUSPEND
    output wire       STK_EN,      // stack and PC change (IEN LOW)
    output wire       R_LOAD,      // auxiliary register loads
    output wire [1:0] R_SEL        // 0 D, 1 PC, 2 R + D + Cn
);
    localparam SRC_0 = 2'd0, SRC_PC = 2'd1, SRC_R = 2'd2, SRC_S = 2'd3;
    wire [4:0] op = (I[4] && CC_n) ? 5'd1 : I;

    always @* begin
        A_SRC = SRC_PC; B_D = 1'b0; B_R = 1'b0; ADD = 1'b0;
        TO_PC = 1'b0; INC_OK = 1'b1;
        PUSH_PC = 1'b0; PUSH_D = 1'b0; POP = 1'b0; RST_SP = 1'b0; Y_OFF = 1'b0;
        case (op)
            5'd0:  begin A_SRC = SRC_0; TO_PC = 1'b1; RST_SP = 1'b1; end    // RESET
            5'd1:  ;                                                       // FETCH PC
            5'd2:  A_SRC = SRC_R;                                          // FETCH R
            5'd3:  begin A_SRC = SRC_0; B_D = 1'b1; end                    // FETCH D
            5'd4:  begin A_SRC = SRC_R; B_D = 1'b1; ADD = 1'b1; end        // FETCH R + D
            5'd5:  begin B_D = 1'b1; ADD = 1'b1; end                       // FETCH PC + D
            5'd6:  begin B_R = 1'b1; ADD = 1'b1; end                       // FETCH PC + R
            5'd7:  begin A_SRC = SRC_S; B_D = 1'b1; ADD = 1'b1; end        // FETCH S + D
            5'd8:  ;                                                       // FETCH PC -> R
            5'd9:  begin A_SRC = SRC_R; B_D = 1'b1; ADD = 1'b1; end        // FETCH R + D -> R
            5'd10: ;                                                       // LOAD R
            5'd11: PUSH_PC = 1'b1;                                         // PUSH PC
            5'd12: PUSH_D = 1'b1;                                          // PUSH D
            5'd13: begin A_SRC = SRC_S; POP = 1'b1; end                    // POP S
            5'd14: POP = 1'b1;                                             // POP PC
            5'd15: INC_OK = 1'b0;                                          // HOLD
            5'd16, 5'd22: begin A_SRC = SRC_R; TO_PC = 1'b1; end           // JUMP / JSB R
            5'd17, 5'd23: begin A_SRC = SRC_0; B_D = 1'b1; TO_PC = 1'b1; end   // D
            5'd18, 5'd24: begin A_SRC = SRC_0; TO_PC = 1'b1; end           // "0"
            5'd19, 5'd25: begin A_SRC = SRC_R; B_D = 1'b1; ADD = 1'b1; TO_PC = 1'b1; end
            5'd20, 5'd26: begin B_D = 1'b1; ADD = 1'b1; TO_PC = 1'b1; end  // PC + D
            5'd21, 5'd27: begin B_R = 1'b1; ADD = 1'b1; TO_PC = 1'b1; end  // PC + R
            5'd28: begin A_SRC = SRC_S; TO_PC = 1'b1; POP = 1'b1; end      // RETURN S
            5'd29: begin A_SRC = SRC_S; B_D = 1'b1; ADD = 1'b1; TO_PC = 1'b1; POP = 1'b1; end
            5'd30: INC_OK = 1'b0;                                          // conditional HOLD
            default: begin INC_OK = 1'b0; Y_OFF = 1'b1; end                // 31 SUSPEND
        endcase
        if (op >= 5'd22 && op <= 5'd27)
            PUSH_PC = 1'b1;
    end

    // R: RE LOW loads D unless instruction 8 or 9 runs with IEN LOW; with
    // IEN LOW, 8 loads PC, 9 loads R + D + Cn, and 10 loads D whatever RE is.
    assign STK_EN = !IEN_n;
    assign R_SEL  = (!IEN_n && op == 5'd8) ? 2'd1 : (!IEN_n && op == 5'd9) ? 2'd2 : 2'd0;
    assign R_LOAD = (!IEN_n && (op == 5'd8 || op == 5'd9 || op == 5'd10)) || !RE_n;
endmodule
