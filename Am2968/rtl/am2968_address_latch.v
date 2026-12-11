`default_nettype none
// Am2968 input latches: row (A0-A8), column (A9-A17) and bank select
// (SEL1-SEL0), twenty in all, transparent while LE is HIGH.
module am2968_address_latch (
    input  wire        LE,
    input  wire [17:0] A,
    input  wire [1:0]  SEL,
    output reg  [8:0]  ROW,
    output reg  [8:0]  COL,
    output reg  [1:0]  BANK
);
    always_latch
        if (LE) begin
            ROW = A[8:0];
            COL = A[17:9];
            BANK = SEL;
        end
endmodule
