`default_nettype none
// Am2910 stack: STACK_DEPTH words of 12 bits. A push writes uPC at the stack
// pointer, or over the top word when the stack is full. F is the top word
// (the bottom word when the stack is empty, which is undefined on the original).
module am2910_stack #(
    parameter STACK_DEPTH = 9
) (
    input  wire                                CP,
    input  wire                                PUSH,
    input  wire                                FULL,
    input  wire [$clog2(STACK_DEPTH + 1)-1:0] SP,
    input  wire [11:0]                         DIN,
    output wire [11:0]                         F
);
    localparam SPW = $clog2(STACK_DEPTH + 1);
    localparam [SPW-1:0] TOP = STACK_DEPTH[SPW-1:0] - 1'b1;

    reg [11:0] mem [0:STACK_DEPTH-1];
    wire [SPW-1:0] wa = FULL ? TOP : SP;

    assign F = (SP == 0) ? mem[0] : mem[SP - 1'b1];
    always @(posedge CP)
        if (PUSH)
            mem[wa] <= DIN;
endmodule
