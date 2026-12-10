`default_nettype none
// Am2909 stack pointer: a 2-bit up/down counter that points at the last
// word written (STK0). With FILE ENABLE LOW it counts up on a push (PUP HIGH)
// and down on a pop. It wraps round: there is no overflow detection.
module am2909_stack_pointer (
    input  wire       CP,
    input  wire       FE_n,
    input  wire       PUP,
    output reg  [1:0] SP,
    output wire [1:0] SP_UP       // where a push writes
);
    assign SP_UP = SP + 2'd1;
    always @(posedge CP)
        if (!FE_n)
            SP <= PUP ? SP_UP : SP - 2'd1;
endmodule
