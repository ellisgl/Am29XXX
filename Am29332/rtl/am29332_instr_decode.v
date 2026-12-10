`default_nettype none
// Instruction decode: I6-I0 is the opcode; I8-I7 is the byte width for
// format 1 (00 = 4 bytes, 01 = 1, 10 = 2, 11 = 3) and, for format 2
// (opcodes 60-7F), selects the position (I8) and width (I7) sources.
module am29332_instr_decode (
    input  wire [8:0]  I,
    output wire [6:0]  OP,
    output wire [1:0]  BWC,
    output wire [31:0] BM,         // selected bytes
    output wire [4:0]  MSB,        // 8 x bytes - 1
    output wire        P_REG,
    output wire        W_REG
);
    assign OP    = I[6:0];
    assign BWC   = I[8:7];
    wire [1:0] nbm1 = I[8:7] - 2'd1;        // 00 -> 3
    assign MSB   = {nbm1, 3'b111};
    assign BM    = (I[8:7] == 2'd1) ? 32'h000000FF : (I[8:7] == 2'd2) ? 32'h0000FFFF :
                   (I[8:7] == 2'd3) ? 32'h00FFFFFF : 32'hFFFFFFFF;
    assign P_REG = I[8];
    assign W_REG = I[7];
endmodule
