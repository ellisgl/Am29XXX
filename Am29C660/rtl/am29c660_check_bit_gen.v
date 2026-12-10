`default_nettype none
// Am29C660 check bit generation (Tables 4 and 7): XOR (C1, C2: XNOR) of the
// participating Data Input Latch bits. In the lower slice of a 64-bit word
// (ID 10) these are plain partial parities; the upper slice (ID 11) applies
// the odd-parity inversion.
module am29c660_check_bit_gen (
    input  wire [31:0] D,
    input  wire [1:0]  ID,
    output wire [7:0]  G
);
    `include "am29c660_codes.vh"
    localparam [7:0] ODD_BITS = 8'b0000_1100;    // C1, C2: odd parity

    wire [6:0] g32 = {^(D & M32_C16), ^(D & M32_C8), ^(D & M32_C4), ^(D & M32_C2),
                      ^(D & M32_C1), ^(D & M32_C0), ^(D & M32_CX)};
    wire [7:0] gl  = {^(D & M64L_C32), ^(D & M64L_C16), ^(D & M64L_C8), ^(D & M64L_C4),
                      ^(D & M64L_C2), ^(D & M64L_C1), ^(D & M64L_C0), ^(D & M64L_CX)};
    wire [7:0] gh  = {^(D & M64H_C32), ^(D & M64H_C16), ^(D & M64H_C8), ^(D & M64H_C4),
                      ^(D & M64H_C2), ^(D & M64H_C1), ^(D & M64H_C0), ^(D & M64H_CX)};

    assign G = (ID == 2'b10) ? gl :
               (ID == 2'b11) ? gh ^ ODD_BITS :
                               {1'b0, g32 ^ ODD_BITS[6:0]};
endmodule
