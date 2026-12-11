`default_nettype none
// Am29114 vector-enable flip-flop (the VEN pin, LOW = set): set on each clock
// while an unmasked request waits and CASIN2 is LOW, else cleared.
module am29114_vector_enable (
    input  wire CP,
    input  wire DET,
    input  wire CASIN2,
    output reg  VEN_n
);
    always @(posedge CP) VEN_n <= !(DET && !CASIN2);
endmodule
