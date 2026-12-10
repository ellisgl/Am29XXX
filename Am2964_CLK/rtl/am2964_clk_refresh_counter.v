`default_nettype none
// Am2964_CLK refresh counter: samples the end of a refresh cycle (the rising
// edge of RFSH_n | RASI_n) with CLK and advances on the edge that sees it.
// CLR_n LOW clears it at the clock edge.
module am2964_clk_refresh_counter (
    input  wire       CLK,
    input  wire       RFSH_n,
    input  wire       RASI_n,
    input  wire       CLR_n,
    output reg  [7:0] CNT
);
    wire rfc = RFSH_n | RASI_n;               // LOW while a refresh RAS cycle runs
    reg  RFC_R;
    always @(posedge CLK) begin
        RFC_R <= rfc;
        if (!CLR_n)
            CNT <= 8'h00;
        else if (rfc && !RFC_R)
            CNT <= CNT + 8'd1;
    end
endmodule
