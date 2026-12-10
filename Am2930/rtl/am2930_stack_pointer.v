`default_nettype none
// Am2930 stack pointer: points at the last word written. 0 = empty, 17 =
// full; pushes and pops are blocked at the limits. FULL is LOW when full, or
// during the push that fills it (the 17th).
module am2930_stack_pointer (
    input  wire       CP,
    input  wire       EN,
    input  wire       RST,
    input  wire       PUSH,
    input  wire       POP,
    output reg  [4:0] SP,
    output wire       FULL,
    output wire       EMPTY_n,
    output wire       FULL_n
);
    wire   empty   = (SP == 5'd0);
    assign FULL    = (SP == 5'd17);
    assign EMPTY_n = !empty;
    assign FULL_n  = !(FULL || (SP == 5'd16 && PUSH));
    always @(posedge CP)
        if (EN) begin
            if (RST)                SP <= 5'd0;
            else if (PUSH && !FULL) SP <= SP + 5'd1;
            else if (POP && !empty) SP <= SP - 5'd1;
        end
endmodule
