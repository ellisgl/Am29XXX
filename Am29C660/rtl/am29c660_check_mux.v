`default_nettype none
// Am29C660 check bit multiplexer (block diagram, MUX before the syndrome
// generation): the Check Bit Input Latch, or the Diagnostic Latch's check
// bits in the diagnostic modes. The upper slice of a 64-bit word (ID 11)
// always uses the Check Bit Input Latch, which holds the lower slice's SC.
module am29c660_check_mux (
    input  wire [7:0] CL,
    input  wire [7:0] DL,
    input  wire       USE_DL,
    input  wire [1:0] ID,
    output wire [7:0] M
);
    assign M = (USE_DL && ID != 2'b11) ? DL : CL;
endmodule
