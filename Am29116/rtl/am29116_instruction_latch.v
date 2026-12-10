`default_nettype none
// Instruction latch: makes immediate instructions take two cycles.
//
// Normally transparent: INSTR = I. When the decoder reports an immediate
// instruction (one that uses I as an operand) and IEN_n is LOW, the instruction
// is captured at the end of the first cycle and PHASE2 goes HIGH. During the
// second cycle INSTR is the held instruction and the I pins carry the
// immediate data. At the end of the second cycle the latch goes transparent
// again (datasheet Rev E p9, "Instruction Latch and Decoder", and the CP pin
// description on p6).
module am29116_instruction_latch (
    input  wire        CP,
    input  wire        IEN_n,
    input  wire [15:0] I,
    input  wire        IMM,      // decoder: INSTR is an immediate instruction
    output wire [15:0] INSTR,
    output reg         PHASE2    // second (data) cycle of an immediate instruction
);
    reg [15:0] held;

    initial PHASE2 = 1'b0;

    always @(posedge CP)
        if (PHASE2)
            PHASE2 <= 1'b0;
        else if (IMM && !IEN_n) begin
            held   <= I;
            PHASE2 <= 1'b1;
        end

    assign INSTR = PHASE2 ? held : I;
endmodule
