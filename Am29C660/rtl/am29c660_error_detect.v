`default_nettype none
// Am29C660 error detection (Tables 5 and 8): ERROR LOW for a non-zero
// syndrome; MULT ERROR LOW unless it is a single data bit (a column of the
// code) or a single check bit. Both HIGH except in the Detect modes.
module am29c660_error_detect (
    input  wire [7:0] S,
    input  wire [1:0] ID,
    input  wire       DET,
    output wire       ERROR_n,
    output wire       MULT_n
);
    `include "am29c660_codes.vh"

    wire [7:0] sm = (ID == 2'b00) ? {1'b0, S[6:0]} : S;
    wire [31:0] hit32, hitl, hith;
    genvar i;
    generate
        for (i = 0; i < 32; i = i + 1) begin : g_col
            assign hit32[i] = sm == {1'b0, M32_C16[i], M32_C8[i], M32_C4[i], M32_C2[i],
                                    M32_C1[i], M32_C0[i], M32_CX[i]};
            assign hitl[i]  = sm == {M64L_C32[i], M64L_C16[i], M64L_C8[i], M64L_C4[i],
                                    M64L_C2[i], M64L_C1[i], M64L_C0[i], M64L_CX[i]};
            assign hith[i]  = sm == {M64H_C32[i], M64H_C16[i], M64H_C8[i], M64H_C4[i],
                                    M64H_C2[i], M64H_C1[i], M64H_C0[i], M64H_CX[i]};
        end
    endgenerate

    wire data_bit  = (ID == 2'b00) ? |hit32 : (|hitl || |hith);
    wire check_bit = sm != 8'h00 && (sm & (sm - 8'h01)) == 8'h00;

    assign ERROR_n = !(DET && sm != 8'h00);
    assign MULT_n  = !(DET && sm != 8'h00 && !data_bit && !check_bit);
endmodule
