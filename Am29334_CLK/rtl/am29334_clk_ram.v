`default_nettype none
// Am29334_CLK dual-access RAM, 64 x 18 as two 9-bit bytes per word, written
// on the rising CLK edge. QA/QB are the words at the side addresses as they
// will be after the edge (write-through, as the chip reads the data being
// written); when both sides write the same byte, side B wins, as in
// ../Am29334.
module am29334_clk_ram (
    input  wire        CLK,
    input  wire [5:0]  ADDR_A,
    input  wire [5:0]  ADDR_B,
    input  wire [1:0]  BE_A,
    input  wire [1:0]  BE_B,
    input  wire [17:0] DA,
    input  wire [17:0] DB,
    output wire [17:0] QA,
    output wire [17:0] QB
);
    reg [8:0] mem_lo [0:63];      // bits 0-8
    reg [8:0] mem_hi [0:63];      // bits 9-17

    always @(posedge CLK) begin
        if (BE_A[0]) mem_lo[ADDR_A] <= DA[8:0];
        if (BE_A[1]) mem_hi[ADDR_A] <= DA[17:9];
        if (BE_B[0]) mem_lo[ADDR_B] <= DB[8:0];     // after A: B wins
        if (BE_B[1]) mem_hi[ADDR_B] <= DB[17:9];
    end

    // The value a byte of word ADDR will have after the edge.
    function [8:0] next_byte(input [5:0] addr, input [8:0] old,
                             input wa, input [5:0] aa, input [8:0] da,
                             input wb, input [5:0] ab, input [8:0] db);
        next_byte = (wb && ab == addr) ? db : (wa && aa == addr) ? da : old;
    endfunction

    assign QA = {next_byte(ADDR_A, mem_hi[ADDR_A], BE_A[1], ADDR_A, DA[17:9], BE_B[1], ADDR_B, DB[17:9]),
                 next_byte(ADDR_A, mem_lo[ADDR_A], BE_A[0], ADDR_A, DA[8:0],  BE_B[0], ADDR_B, DB[8:0])};
    assign QB = {next_byte(ADDR_B, mem_hi[ADDR_B], BE_A[1], ADDR_A, DA[17:9], BE_B[1], ADDR_B, DB[17:9]),
                 next_byte(ADDR_B, mem_lo[ADDR_B], BE_A[0], ADDR_A, DA[8:0],  BE_B[0], ADDR_B, DB[8:0])};
endmodule
