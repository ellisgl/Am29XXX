`default_nettype none
// Am29112 stack multiplexer: the push that saves the interrupt return
// address (INTRTN) takes the stack port in the first cycle of the service
// routine. The datasheet forbids stack instructions there; this replica
// drops theirs. Otherwise the instruction's pop, push and push value.
module am29112_stack_mux (
    input  wire       PUSH_PEND,
    input  wire       RUN,
    input  wire       POP,
    input  wire       PUSH,
    input  wire       SP_CLR,
    input  wire [7:0] PUSH_V,
    input  wire [7:0] INTRTN,
    output wire       ST_POP,
    output wire       ST_PUSH,
    output wire       ST_SP_CLR,
    output wire [7:0] ST_DIN
);
    assign ST_POP    = !PUSH_PEND & RUN & POP;
    assign ST_PUSH   = PUSH_PEND | (RUN & PUSH);
    assign ST_DIN    = PUSH_PEND ? INTRTN : PUSH_V;
    assign ST_SP_CLR = RUN & SP_CLR;
endmodule
