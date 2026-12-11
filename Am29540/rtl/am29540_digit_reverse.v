`default_nettype none
// Am29540 digit reversal: the low W digits of X reversed, in bits (RADIX4
// LOW) or in base-4 digits (RADIX4 HIGH). X must have no digits above W.
module am29540_digit_reverse (
    input  wire [15:0] X,
    input  wire [4:0]  W,
    input  wire        RADIX4,
    output wire [15:0] Y
);
    reg [15:0] rb, rd;
    integer k;
    always @* begin
        for (k = 0; k < 16; k = k + 1) rb[k] = X[15 - k];
        for (k = 0; k < 8; k = k + 1) rd[2 * k +: 2] = X[14 - 2 * k +: 2];
    end
    wire [4:0] wb = RADIX4 ? {W[3:0], 1'b0} : W;
    assign Y = (RADIX4 ? rd : rb) >> (5'd16 - wb);
endmodule
