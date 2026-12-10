`default_nettype none
// Am29338 empty and almost-empty generate (Figure 1): EMPTY when every slice
// is empty, A-EMPTY (fewer than four bytes) when any slice is.
module am29338_empty_generate (
    input  wire [3:0] SLICE_EMPTY,
    output wire       EMPTY,
    output wire       A_EMPTY
);
    assign EMPTY   = &SLICE_EMPTY;
    assign A_EMPTY = |SLICE_EMPTY;
endmodule
