`default_nettype none
// Am2968 refresh counters: row and column (9 bits each) and bank (2 bits,
// CNTR1-CNTR0), stepped on the HIGH-to-LOW transition of RASI. Refresh
// without scrubbing (MC 00) steps the row counter; refresh with scrubbing
// (MC 01) steps the row counter, the column counter when the row counter
// wraps, and the bank counter when both wrap; Clear Refresh Counter (MC 11)
// clears all three; Read/Write (MC 10) leaves them.
module am2968_refresh_counter (
    input  wire       RASI,
    input  wire [1:0] MC,           // MC1 MC0
    output reg  [8:0] ROW,
    output reg  [8:0] COL,
    output reg  [1:0] BANK
);
    wire row_end = &ROW, col_end = &COL;
    always @(negedge RASI)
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
