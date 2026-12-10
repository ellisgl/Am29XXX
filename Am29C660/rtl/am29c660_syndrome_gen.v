`default_nettype none
// Am29C660 syndrome generation: the generated check bits XOR the check bits
// read back (Detect modes). In Generate and Initialize the upper slice of a
// 64-bit word (ID 11) still adds its check bit input, the lower slice's
// partial check bits.
module am29c660_syndrome_gen (
    input  wire [7:0] G,
    input  wire [7:0] M,
    input  wire       GEN,
    input  wire [1:0] ID,
    output wire [7:0] S
);
    assign S = (GEN && ID != 2'b11) ? G : G ^ M;
endmodule
