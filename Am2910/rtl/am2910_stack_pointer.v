`default_nettype none
// Am2910 stack pointer: counts the words on the stack (0 = empty). It stops
// at full and at empty. FULL is LOW when the stack is full.
module am2910_stack_pointer #(
    parameter STACK_DEPTH = 9
) (
    input  wire                                CP,
    input  wire [1:0]                          STK,   // 0 hold, 1 push, 2 pop, 3 clear
    output reg  [$clog2(STACK_DEPTH + 1)-1:0] SP,
    output wire                                FULL
);
    localparam SPW = $clog2(STACK_DEPTH + 1);
    localparam [SPW-1:0] SP_FULL = STACK_DEPTH[SPW-1:0];

    assign FULL = (SP == SP_FULL);
    always @(posedge CP) begin
        case (STK)
            2'd1:    if (!FULL) SP <= SP + 1'b1;
            2'd2:    if (SP != 0) SP <= SP - 1'b1;
            2'd3:    SP <= 0;
            default: ;
        endcase
    end
endmodule
