`default_nettype none
// Am2906/Am2907 four-bit odd parity checker/generator: with BE LOW (driving)
// parity of the selected driver inputs I, with BE HIGH (receiving) parity of
// the receiver latches Q. ODD is the XOR of the four bits, as the parity
// output table and the block diagram's gate tree (XNOR, XNOR, AND-OR into a
// NOR) give.
module am2906_parity (
    input  wire       BE_n,
    input  wire [3:0] I,
    input  wire [3:0] Q,
    output wire       ODD
);
    assign ODD = BE_n ? ^Q : ^I;
endmodule
