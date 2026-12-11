`default_nettype none
// Am29540 transform geometry (Figure 1): from the latched length and radix,
// log2 of the point count LG, the number of columns S and the butterflies per
// column NB (as a mask NB-1). Radix-2: N = 2^(TL+1); radix-4: N = 4^(TL/2+1).
module am29540_geometry (
    input  wire [3:0]  TL,
    input  wire        RADIX4,
    output wire [4:0]  LG,          // log2 N, 1..16
    output wire [3:0]  S_M1,        // columns - 1
    output wire [15:0] NB_M1        // butterflies per column - 1
);
    assign LG    = RADIX4 ? {1'b0, TL[3:1], 1'b0} + 5'd2 : {1'b0, TL} + 5'd1;
    assign S_M1  = RADIX4 ? {1'b0, TL[3:1]} : TL;
    assign NB_M1 = (16'hFFFF >> (5'd16 - LG)) >> (RADIX4 ? 2 : 1);
endmodule
