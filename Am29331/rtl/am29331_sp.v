`default_nettype none
// Stack pointer: a modulo-64 counter, the number of items on the stack.
// A-FULL for 28 <= SP <= 63.
module am29331_sp (
    input  wire       CP,
    input  wire       EN,
    input  wire       CLR,
    input  wire       PUSH,
    input  wire       POP,
    output reg  [5:0] SP,
    output wire       AFULL
);
    assign AFULL = SP >= 6'd28;
    always @(posedge CP)
        if (EN) begin
            if (CLR) SP <= 6'd0;
            else if (PUSH && !POP) SP <= SP + 6'd1;
            else if (POP && !PUSH) SP <= SP - 6'd1;
        end
endmodule
