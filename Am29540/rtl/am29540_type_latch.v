`default_nettype none
// Am29540 transform type latch: RADIX 4/2, PSD (LOW: pre-scrambled input) and
// DIT/DIF, transparent while SEL and STRB are both LOW. Q = {RADIX4, PSD_n, DIT}.
module am29540_type_latch (
    input  wire       SEL_n,
    input  wire       STRB_n,
    input  wire [2:0] D,
    output reg  [2:0] Q
);
    always_latch
        if (!SEL_n && !STRB_n) Q = D;
endmodule
