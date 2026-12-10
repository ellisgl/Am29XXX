`default_nettype none
// Register R input mux (Table 2): I4 LOW the R bus, HIGH the ALU F port.
module am29325_r_mux (
    input  wire        I4,
    input  wire [31:0] RIN,
    input  wire [31:0] FALU,
    output wire [31:0] D
);
    assign D = I4 ? FALU : RIN;
endmodule
