`default_nettype none
// Am29C660 correction logic: complements the bit in error of the Data Input
// Latch when correcting; the result feeds the Data Output Latch.
module am29c660_correction_logic (
    input  wire [31:0] D,
    input  wire [31:0] FLIP,
    input  wire        CORR,
    output wire [31:0] DOL_IN
);
    assign DOL_IN = CORR ? D ^ FLIP : D;
endmodule
