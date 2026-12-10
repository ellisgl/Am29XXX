`default_nettype none
// 33 x 16 stack: a top-of-stack register and 32 words below it. With SP
// items, item k (0 = bottom) is in word k mod 32, so pushing onto a full
// stack overwrites the bottom item. A pop with a push replaces TOS
// (Call Coroutine); TOS_C writes the counter into TOS (Swap).
module am29331_stack (
    input  wire        CP,
    input  wire        EN,
    input  wire [4:0]  SP,       // SP mod 32
    input  wire        PUSH,
    input  wire        POP,
    input  wire        TOS_C,
    input  wire [15:0] V,
    input  wire [15:0] C,
    output reg  [15:0] TOS
);
    reg  [15:0] mem [0:31];
    wire [4:0]  below = SP - 5'd1;   // word that receives TOS on a push
    wire [4:0]  under = SP - 5'd2;   // word that becomes TOS on a pop

    always @(posedge CP)
        if (EN) begin
            if (PUSH) begin
                if (!POP) mem[below] <= TOS;
                TOS <= V;
            end else if (POP)
                TOS <= mem[under];
            else if (TOS_C)
                TOS <= C;
        end
endmodule
