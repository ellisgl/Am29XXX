`default_nettype none
// Am2950_CLK flag: set at CLK's rising edge while CE is LOW, cleared at the
// edge where CLR is first seen HIGH (CLR LOW at the edge before). A clear
// wins over a set at the same edge, as in the Am2950's flag table.
module am2950_clk_flag (
    input  wire CLK,
    input  wire CE_n,
    input  wire CLR,
    output reg  F
);
    reg clr_d;
    always @(posedge CLK) begin
        clr_d <= CLR;
        if (CLR && !clr_d) F <= 1'b0;
        else if (!CE_n)    F <= 1'b1;
    end
endmodule
