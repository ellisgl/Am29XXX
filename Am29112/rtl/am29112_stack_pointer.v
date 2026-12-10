`default_nettype none
// Am29112 stack pointer and STKERR. SP counts the words on the stack (0 =
// empty, 33 = full). A cycle may pop, push, or both; both is a pop followed
// by a push, which replaces the top (instruction 20). Pushing onto a full
// stack sets the overflow error (and overwrites the top word); popping an
// empty stack leaves SP at 0 and sets the underflow error. Overflow clears on
// a pop, underflow on a push, both on reset.
module am29112_stack_pointer (
    input  wire       CP,
    input  wire       RST,
    input  wire       SP_CLR,
    input  wire       POP,
    input  wire       PUSH,
    output reg  [5:0] SP,
    output wire [5:0] WADDR,       // where a push writes
    output wire       STKERR
);
    reg ovf, unf;
    assign STKERR = ovf | unf;

    wire [5:0] sp1  = (POP && SP != 6'd0) ? SP - 6'd1 : SP;    // after the pop
    wire       full = (sp1 == 6'd33);
    assign WADDR = full ? 6'd32 : sp1;

    always @(posedge CP) begin
        if (RST) begin
            SP  <= 6'd0;
            ovf <= 1'b0;
            unf <= 1'b0;
        end else begin
            if (SP_CLR)
                SP <= 6'd0;
            else
                SP <= (PUSH && !full) ? sp1 + 6'd1 : sp1;
            ovf <= (ovf && !POP) || (PUSH && full);
            unf <= (unf || (POP && SP == 6'd0)) && !PUSH;
        end
    end
endmodule
