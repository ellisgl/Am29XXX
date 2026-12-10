`default_nettype none
// ALU port S input mux (Table 2): I3 LOW register S, HIGH register F (the
// stored value: the data book requires I3 LOW while F is transparent).
module am29325_s_mux (
    input  wire        I3,
    input  wire [31:0] S,
    input  wire [31:0] FREG,
    output wire [31:0] SP
);
    assign SP = I3 ? FREG : S;
endmodule
