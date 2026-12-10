`default_nettype none
// 16-bit ALU.
//
// Arithmetic ops (SUBR, SUBS, ADD and their carry forms) produce C and OVR.
// For subtraction the carry is NOT borrow, as on the original part.
// Every other op forces C and OVR to zero, which is what the datasheet
// specifies for logic, rotate, merge, compare, prioritize, shift, bit and
// CRC instructions; those results are fed through as ALU_PASS.
//
// BYTE = 1: flags come from the low byte (C and OVR out of bit 7, N = F[7],
// Z = (F[7:0] == 0)). The full 16-bit result is still produced; byte-mode
// destinations only take the low byte.
//
// N is always the top bit of the result (F[15], or F[7] in byte mode). The
// datasheet's byte-mode rotate table prints N = SRC(8-n), which would be
// result bit 0; this is taken to be a misprint for SRC(7-n) = F[7]. See
// docs/datasheet-notes.md, decision 4, for how to change it if that is wrong.
//
// EXNOR updates N like the other logic ops, although the datasheet's flag
// table shows N = 0 for it (decision 1). That choice is made by the decoder,
// which decides whether to load the flags; the ALU always outputs N.
//
// Single-operand ops map onto these: MOVE = PASS, COMP = NOR with S = 0
// (C = OVR = 0), INC = ADD with S = 0 and CIN = 1, NEG = SUBR with S = 0 and
// CIN = 1.
module am29116_alu (
    input  wire [3:0]  OP,
    input  wire        BYTE,
    input  wire        CIN,
    input  wire [15:0] R,
    input  wire [15:0] S,
    output reg  [15:0] F,
    output wire        C,
    output wire        N,
    output wire        OVR,
    output wire        Z
);
`include "am29116_defs.vh"

    // Adder operands.
    reg  [15:0] a, b;
    reg         arith;
    always @* begin
        arith = 1'b1;
        a     = R;
        b     = S;
        case (OP)
            ALU_SUBR,
            ALU_SUBRC: begin 
                a = S;
                b = ~R;
            end
            
            ALU_SUBS,
            ALU_SUBSC: begin
                a = R;
                b = ~S;
            end
            
            ALU_ADD,
            ALU_ADDC: begin
                a = R;
                b = S;
            end
            
            default:
                arith = 1'b0;
        endcase
    end

    wire [16:0] sum = {1'b0, a} + {1'b0, b} + {16'b0, CIN};

    always @* begin
        case (OP)
            ALU_AND:   F = R & S;
            ALU_NAND:  F = ~(R & S);
            ALU_EXOR:  F = R ^ S;
            ALU_NOR:   F = ~(R | S);
            ALU_OR:    F = R | S;
            ALU_EXNOR: F = ~(R ^ S);
            ALU_PASS:  F = R;
            default:   F = arith ? sum[15:0] : 16'h0000;
        endcase
    end

    // Carry out of the top bit and carry into it, for word or byte width.
    wire c_out = BYTE ? (sum[8] ^ a[8] ^ b[8]) : sum[16];
    wire c_msb = BYTE ? (sum[7] ^ a[7] ^ b[7]) : (sum[15] ^ a[15] ^ b[15]);

    assign C   = arith & c_out;
    assign OVR = arith & (c_out ^ c_msb);
    assign N   = BYTE ? F[7] : F[15];
    assign Z   = BYTE ? (F[7:0] == 8'h00) : (F == 16'h0000);
endmodule
