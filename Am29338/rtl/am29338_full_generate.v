`default_nettype none
// Am29338 full and almost-full generate (Figure 1): FULL when every slice is
// full, A-FULL (fewer than four bytes of space) when any slice is.
module am29338_full_generate (
    input  wire [3:0] SLICE_FULL,
    output wire       FULL,
    output wire       A_FULL
);
    assign FULL   = &SLICE_FULL;
    assign A_FULL = |SLICE_FULL;
endmodule
