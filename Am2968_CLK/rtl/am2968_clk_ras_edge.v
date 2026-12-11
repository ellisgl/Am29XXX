`default_nettype none
// Am2968_CLK RASI edge detector: RASI sampled on CLK; FALL is HIGH for the CLK
// cycle in which RASI is LOW after being HIGH at the previous edge.
module am2968_clk_ras_edge (
    input  wire CLK,
    input  wire RASI,
    output wire FALL
);
    reg RASI_Q;
    always @(posedge CLK) RASI_Q <= RASI;
    assign FALL = RASI_Q && !RASI;
endmodule
