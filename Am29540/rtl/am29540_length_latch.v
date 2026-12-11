`default_nettype none
// Am29540 transform length latch: TL3-TL0, transparent while TSEL and TSTRB
// are both LOW.
module am29540_length_latch (
    input  wire       TSEL_n,
    input  wire       TSTRB_n,
    input  wire [3:0] TL,
    output reg  [3:0] Q
);
    always_latch
        if (!TSEL_n && !TSTRB_n) Q = TL;
endmodule
