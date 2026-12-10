`default_nettype none
// Am29112 33 x 8 stack. The top of stack is the word below SP (word 0 while
// the stack is empty).
module am29112_stack (
    input  wire       CP,
    input  wire       WE,
    input  wire [5:0] WADDR,
    input  wire [7:0] DIN,
    input  wire [5:0] SP,
    output wire [7:0] TOS
);
    reg [7:0] mem [0:32];
    assign TOS = mem[(SP == 6'd0) ? 6'd0 : SP - 6'd1];
    always @(posedge CP)
        if (WE)
            mem[WADDR] <= DIN;
endmodule
