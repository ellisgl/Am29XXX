`default_nettype none
// Interrupt mux: the address mux output, or during an accepted interrupt
// the interrupt address on the Y bus. Feeds the address register and the
// comparator.
module am29331_interrupt_mux (
    input  wire        INT,
    input  wire [15:0] ADDR,
    input  wire [15:0] Y_BUS,
    output wire [15:0] NEXT
);
    assign NEXT = INT ? Y_BUS : ADDR;
endmodule
