// Am29C660 check bit codes: for each check bit (CX C0 C1 C2 C4 C8 C16 C32),
// the data bits that take part, as a 32-bit mask of the slice's data bits.
// From Tables 4-1/4-2 (32/39 code) and 7-1..7-4 (64/72 code; L = data bits
// 0-31, H = data bits 32-63). C1 and C2 are odd parity (XNOR).
localparam [31:0] M32_CX  = 32'hb42e4bd1, M32_C0  = 32'h15571557, M32_C1  = 32'ha699a699,
                  M32_C2  = 32'h38e338e3, M32_C4  = 32'hc0fcc0fc, M32_C8  = 32'hff00ff00,
                  M32_C16 = 32'hff0000ff;
localparam [31:0] M64L_CX  = 32'h4b2e4b2e, M64L_C0  = 32'h15571557, M64L_C1  = 32'ha699a699,
                  M64L_C2  = 32'h38e338e3, M64L_C4  = 32'hc0fcc0fc, M64L_C8  = 32'hff00ff00,
                  M64L_C16 = 32'hff0000ff, M64L_C32 = 32'hff0000ff;
localparam [31:0] M64H_CX  = 32'hb4d1b4d1, M64H_C0  = 32'h15571557, M64H_C1  = 32'ha699a699,
                  M64H_C2  = 32'h38e338e3, M64H_C4  = 32'hc0fcc0fc, M64H_C8  = 32'hff00ff00,
                  M64H_C16 = 32'hff0000ff, M64H_C32 = 32'h00ffff00;
