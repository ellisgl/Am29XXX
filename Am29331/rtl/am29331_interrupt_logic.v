`default_nettype none
// Real-time interrupt logic: an interrupt is accepted when INTR and INTEN
// are HIGH and the sequencer is neither reset nor held. INT_PUSH marks the
// next cycle, in which the interrupt return address is pushed.
module am29331_interrupt_logic (
    input  wire CP,
    input  wire EN,
    input  wire RST,
    input  wire HOLD,
    input  wire INTR,
    input  wire INTEN,
    output wire INT,
    output reg  INT_PUSH
);
    assign INT = INTR && INTEN && !RST && !HOLD;
    always @(posedge CP)
        if (EN) INT_PUSH <= INT;
endmodule
