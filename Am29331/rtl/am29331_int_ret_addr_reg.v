`default_nettype none
// Interrupt return address register: the address mux output, every cycle.
module am29331_int_ret_addr_reg (
    input  wire        CP,
    input  wire        EN,
    input  wire        RST,
    input  wire [15:0] D,
    output reg  [15:0] Q
);
    always @(posedge CP)
        if (EN) Q <= RST ? 16'h0000 : D;
endmodule
