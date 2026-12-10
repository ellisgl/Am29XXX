`default_nettype none
// Am2930 17 x 4 register stack (LIFO), words 1..17. A push writes word
// SP + 1. S, the top of stack, reads 0 while the stack is empty (the
// datasheet does not say).
module am2930_stack (
    input  wire       CP,
    input  wire       WE,
    input  wire [4:0] SP,
    input  wire [3:0] DIN,
    output wire [3:0] S
);
    reg [3:0] ram [1:17];
    assign S = (SP == 5'd0) ? 4'h0 : ram[SP];
    always @(posedge CP)
        if (WE)
            ram[SP + 5'd1] <= DIN;
endmodule
