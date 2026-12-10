// Am29C327 ALU multiplier: one unsigned 64 x 64 array, shared by the
// floating-point significands (56 bits) and the integer magnitudes.
module am29327_multiplier (
    input  wire [63:0]  a,
    input  wire [63:0]  b,
    output wire [127:0] p
);
    assign p = a * b;
endmodule
