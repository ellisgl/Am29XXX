`default_nettype none
// Am29338 memory slice RAM, 32 x 9, with independent write and read ports
// (Figure 2). The write is level-sensitive, as on the chip: the addressed
// row follows D while WE is HIGH (QCLK LOW). Written as always_latch: read
// this file as SystemVerilog.
module am29338_slice_ram (
    input  wire       WE,
    input  wire [4:0] WADDR,
    input  wire [8:0] D,
    input  wire [4:0] RADDR,
    output wire [8:0] Q
);
    reg [8:0] mem [0:31];

    genvar w;
    generate
        for (w = 0; w < 32; w = w + 1) begin : g_row
            wire we_row = WE && WADDR == w;
            always_latch
                if (we_row)
                    mem[w] = D;
        end
    endgenerate

    assign Q = mem[RADDR];
endmodule
