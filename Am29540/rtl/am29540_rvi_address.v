`default_nettype none
// Am29540 real-valued-input data address counters, AS 12-15 (from the RVI
// flow graph): 2N = 2^(TL+2) points, column P of N/4 butterflies on four
// addresses A, A+1, A+2^(P+1), A+2^(P+1)+1 with
// A = (B >> P) << (P+2) | (B mod 2^P) << 1. KNZ is HIGH when the butterfly's
// rotation k = rev_(TL-P)(B >> P) * 2^P is not zero. The RVI offset is
// OR'ed above 2N.
module am29540_rvi_address (
    input  wire [1:0]  AS,
    input  wire [3:0]  TL,
    input  wire [3:0]  P,
    input  wire [15:0] B,
    input  wire [15:0] OFFR,
    output wire [15:0] ADDR,
    output wire        KNZ
);
    wire [4:0]  rl   = {1'b0, TL} + 5'd2;
    wire [15:0] mask = rl >= 5'd16 ? 16'hFFFF : ~(16'hFFFF << rl);
    wire [15:0] hi   = B >> P;
    wire [15:0] a    = (hi << (P + 4'd2)) | ((B & ~(16'hFFFF << P)) << 1);
    wire [15:0] d    = {15'd0, AS[0]} | (AS[1] ? 16'd2 << P : 16'd0);
    assign ADDR = ((a + d) & mask) | (OFFR & ~mask);
    wire [3:0]  w    = TL - P;
    assign KNZ  = (hi & ~(16'hFFFF << w)) != 16'd0;
endmodule
