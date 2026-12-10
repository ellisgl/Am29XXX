`default_nettype none
// Stack mux: the item to push. The interrupt return address in the cycle
// after an interrupt is accepted, else INC, D or the counter.
module am29331_stack_mux (
    input  wire        INT_PUSH,
    input  wire [1:0]  PSEL,
    input  wire [15:0] IRAR,
    input  wire [15:0] INC,
    input  wire [15:0] D,
    input  wire [15:0] C,
    output wire [15:0] V
);
    assign V = INT_PUSH ? IRAR : (PSEL == 2'd1) ? D : (PSEL == 2'd2) ? C : INC;
endmodule
