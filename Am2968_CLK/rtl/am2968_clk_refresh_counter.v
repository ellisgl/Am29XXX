`default_nettype none
// Am2968_CLK refresh counters: the Am2968's, stepped on the CLK edge that sees
// RASI's HIGH-to-LOW transition (FALL) instead of on RASI itself.
module am2968_clk_refresh_counter (
    input  wire       CLK,
    input  wire       FALL,
    input  wire [1:0] MC,
    output reg  [8:0] ROW,
    output reg  [8:0] COL,
    output reg  [1:0] BANK
);
    wire row_end = &ROW, col_end = &COL;
    always @(posedge CLK)
        if (FALL)
            case (MC)
                2'b00: ROW <= ROW + 9'd1;
                2'b01: begin
                    ROW <= ROW + 9'd1;
                    if (row_end) COL <= COL + 9'd1;
                    if (row_end && col_end) BANK <= BANK + 2'd1;
                end
                2'b11: begin ROW <= 9'd0; COL <= 9'd0; BANK <= 2'd0; end
                default: ;
            endcase
endmodule
