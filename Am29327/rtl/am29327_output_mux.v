// Am29C327 output multiplexer: FSEL HIGH puts the most-significant 32 bits of
// the F register on the F bus, LOW the least-significant 32 bits.
module am29327_output_mux (
    input  wire        FSEL,
    input  wire [63:0] f,
    output wire [31:0] y
);
    assign y = FSEL ? f[63:32] : f[31:0];
endmodule
