// Am29C327 F register: the 64-bit ALU result, loaded on the rising CLK edge
// when ENF is LOW; transparent when M17 is HIGH.
module am29327_f_register (
    input  wire        CLK,
    input  wire        ENF_n,
    input  wire        M17,
    input  wire [63:0] d,
    output wire [63:0] q
);
    reg [63:0] f;
    always @(posedge CLK)
        if (!ENF_n)
            f <= d;
    assign q = M17 ? d : f;
endmodule
