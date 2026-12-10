`default_nettype none
// Instruction decode (Tables 1 and 2). FC overrides the instruction with
// CONTINUE. For I5I4 = 00/01/10 the condition is (TEST or I5) xor I4.
//   YSEL:   0 INC, 1 D, 2 A, 3 D:M, 4 TOS
//   PSEL:   push data 0 INC, 1 D, 2 counter
//   CSEL:   counter 0 hold, 1 D, 2 A, 3 TOS, 4 C - 1
module am29331_instr_decode (
    input  wire [5:0] I,
    input  wire       FC,
    input  wire       TEST,
    input  wire       C_IS_1,
    output reg  [2:0] YSEL,
    output reg        PUSH,
    output reg        POP,
    output reg  [1:0] PSEL,
    output reg  [2:0] CSEL,
    output reg        TOS_C,      // Swap: TOS <- C
    output reg        RESET_SP,
    output reg        COMP_SET,
    output reg        COMP_CLR,
    output wire       D_TOS       // D-bus mux: TOS (Pop D), else SP
);
    wire [5:0] inst = FC ? 6'h30 : I;
    wire       cond = (TEST | inst[5]) ^ inst[4];
    wire [1:0] k    = inst[1:0];

    assign D_TOS = inst == 6'h34;

    always @* begin
        YSEL = 3'd0; PUSH = 1'b0; POP = 1'b0; PSEL = 2'd0; CSEL = 3'd0;
        TOS_C = 1'b0; RESET_SP = 1'b0; COMP_SET = 1'b0; COMP_CLR = 1'b0;
        if (inst[5:4] != 2'b11) begin
            if (inst[3:2] != 2'b11) begin
                // Goto / Call / Exit / End for to D, A or D:M
                case (k)
                    2'd0: if (cond) YSEL = {1'b0, inst[3:2]} + 3'd1;
                    2'd1: if (cond) begin YSEL = {1'b0, inst[3:2]} + 3'd1; PUSH = 1'b1; end
                    2'd2: if (cond) begin YSEL = {1'b0, inst[3:2]} + 3'd1; POP = 1'b1; end
                    default: begin
                        CSEL = 3'd4;
                        if (cond && !C_IS_1) YSEL = {1'b0, inst[3:2]} + 3'd1;
                    end
                endcase
            end else begin
                case (k)
                    2'd0: if (cond) YSEL = 3'd4; else POP = 1'b1;            // End Loop
                    2'd1: if (cond) begin YSEL = 3'd4; POP = 1'b1; PUSH = 1'b1; end  // Call Coroutine
                    2'd2: if (cond) begin YSEL = 3'd4; POP = 1'b1; end      // Return
                    default: begin                                          // End for
                        CSEL = 3'd4;
                        if (cond && !C_IS_1) YSEL = 3'd4; else POP = 1'b1;
                    end
                endcase
            end
        end else begin
            case (inst[3:0])
                4'h1: begin PUSH = 1'b1; CSEL = 3'd1; end                   // For D
                4'h2: CSEL = 3'd4;                                          // Decrement
                4'h3: PUSH = 1'b1;                                          // Loop
                4'h4: POP = 1'b1;                                           // Pop D
                4'h5: begin PUSH = 1'b1; PSEL = 2'd1; end                   // Push D
                4'h6: RESET_SP = 1'b1;                                      // Reset SP
                4'h7: begin PUSH = 1'b1; CSEL = 3'd2; end                   // For A
                4'h8: begin POP = 1'b1; CSEL = 3'd3; end                    // Pop C
                4'h9: begin PUSH = 1'b1; PSEL = 2'd2; end                   // Push C
                4'hA: begin TOS_C = 1'b1; CSEL = 3'd3; end                  // Swap
                4'hB: begin PUSH = 1'b1; PSEL = 2'd2; CSEL = 3'd1; end      // Push C Load D
                4'hC: CSEL = 3'd1;                                          // Load D
                4'hD: CSEL = 3'd2;                                          // Load A
                4'hE: COMP_SET = 1'b1;                                      // Set
                4'hF: COMP_CLR = 1'b1;                                      // Clear
                default: ;                                                  // Continue
            endcase
        end
    end
endmodule
