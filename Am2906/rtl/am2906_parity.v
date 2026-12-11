`default_nettype none
// Am2906/Am2907 four-bit odd parity checker/generator: with BE LOW (driving)
// parity of the selected driver inputs I, with BE HIGH (receiving) parity of
// the receiver latches Q. ODD is HIGH when the four bits hold an even number
// of 1s, so the five bits together are odd.
module am2906_parity (
    input  wire       BE_n,
    input  wire [3:0] I,
    input  wire [3:0] Q,
    output wire       ODD
);
    assign ODD = BE_n ? ~^Q : ~^I;
endmodule
