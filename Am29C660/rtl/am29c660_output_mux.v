`default_nettype none
// Am29C660 SC output multiplexer: the Check Bit Input Latch in Pass-Thru,
// the Diagnostic Latch's check bits in Diagnostic Generate (the upper slice
// of a 64-bit word passes its Check Bit Input Latch, i.e. the lower slice's
// output), otherwise the syndrome / check bits. SC7 is HIGH in the 32-bit
// code.
module am29c660_output_mux (
    input  wire [7:0] S,
    input  wire [7:0] CL,
    input  wire [7:0] DL,
    input  wire       PASS,
    input  wire       DGEN,
    input  wire [1:0] ID,
    output wire [7:0] SC
);
    wire [7:0] v = (PASS || (DGEN && ID == 2'b11)) ? CL : DGEN ? DL : S;
    assign SC = {v[7] || ID == 2'b00, v[6:0]};
endmodule
