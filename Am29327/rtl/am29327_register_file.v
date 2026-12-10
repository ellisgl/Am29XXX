// Am29C327 register file: RF0-RF7, each 64 bits plus a precision bit taken
// from S/DF of the result, written on the rising CLK edge when ENRF is LOW.
module am29327_register_file (
    input  wire         CLK,
    input  wire         ENRF_n,
    input  wire [2:0]   RFSEL,
    input  wire [63:0]  d,
    input  wire         sd,
    output wire [519:0] rf             // {RF7 .. RF0}, each {dbl, word}
);
    reg [64:0] mem [0:7];
    always @(posedge CLK)
        if (!ENRF_n)
            mem[RFSEL] <= {!sd, d};
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : g_rf
            assign rf[65 * i +: 65] = mem[i];
        end
    endgenerate
endmodule
