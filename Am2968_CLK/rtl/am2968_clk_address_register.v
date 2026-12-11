`default_nettype none
// Am2968_CLK input registers: the Am2968's row, column and bank select
// latches as flip-flops, loaded on the rising CLK edge while LE is HIGH.
module am2968_clk_address_register (
    input  wire        CLK,
    input  wire        LE,
    input  wire [17:0] A,
    input  wire [1:0]  SEL,
    output reg  [8:0]  ROW,
    output reg  [8:0]  COL,
    output reg  [1:0]  BANK
);
    always @(posedge CLK)
        if (LE) begin
            ROW <= A[8:0];
            COL <= A[17:9];
            BANK <= SEL;
        end
endmodule
