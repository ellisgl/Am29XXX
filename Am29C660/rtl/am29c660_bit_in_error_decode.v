`default_nettype none
// Am29C660 bit-in-error decode: one flip bit per data bit of the slice, set
// when the syndrome is that bit's column (32/39 code, or the 64/72 code's
// bits 0-31 or 32-63).
module am29c660_bit_in_error_decode (
    input  wire [7:0]  X,
    input  wire [1:0]  ID,
    output wire [31:0] FLIP
);
    `include "am29c660_codes.vh"

    genvar i;
    generate
        for (i = 0; i < 32; i = i + 1) begin : g_bit
            wire c32 = X[6:0] == {M32_C16[i], M32_C8[i], M32_C4[i], M32_C2[i],
                                  M32_C1[i], M32_C0[i], M32_CX[i]};
            wire cl  = X == {M64L_C32[i], M64L_C16[i], M64L_C8[i], M64L_C4[i],
                             M64L_C2[i], M64L_C1[i], M64L_C0[i], M64L_CX[i]};
            wire ch  = X == {M64H_C32[i], M64H_C16[i], M64H_C8[i], M64H_C4[i],
                             M64H_C2[i], M64H_C1[i], M64H_C0[i], M64H_CX[i]};
            assign FLIP[i] = (ID == 2'b10) ? cl : (ID == 2'b11) ? ch : c32;
        end
    endgenerate
endmodule
