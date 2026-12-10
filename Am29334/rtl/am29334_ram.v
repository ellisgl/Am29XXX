`default_nettype none
// Am29334 dual-access RAM, 64 x 18, as two 9-bit bytes per word. Writes are
// level-sensitive, as on the chip: a byte follows its data input while its
// enable is active. A read of a word being written shows the data being
// written. When both sides write the same byte the chip's result is
// undefined; here side B wins. Written as always_latch: read this file as
// SystemVerilog.
module am29334_ram (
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

    wire [8:0] da_lo = DA[8:0], da_hi = DA[17:9];
    wire [8:0] db_lo = DB[8:0], db_hi = DB[17:9];

    genvar w;
    generate
        for (w = 0; w < 64; w = w + 1) begin : g_word
            wire wa_lo = BE_A[0] && ADDR_A == w, wb_lo = BE_B[0] && ADDR_B == w;
            wire wa_hi = BE_A[1] && ADDR_A == w, wb_hi = BE_B[1] && ADDR_B == w;
            always_latch begin
                if (wb_lo)      mem_lo[w] = db_lo;
                else if (wa_lo) mem_lo[w] = da_lo;
            end
            always_latch begin
                if (wb_hi)      mem_hi[w] = db_hi;
                else if (wa_hi) mem_hi[w] = da_hi;
            end
        end
    endgenerate

    assign QA = {mem_hi[ADDR_A], mem_lo[ADDR_A]};
    assign QB = {mem_hi[ADDR_B], mem_lo[ADDR_B]};
endmodule
