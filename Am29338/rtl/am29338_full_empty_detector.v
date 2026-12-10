`default_nettype none
// Am29338 slice full/empty detector (Figure 2): the slice is empty when its
// queue and dequeue pointers are equal, and full when they differ by 32
// rows (same RAM address, opposite wrap bits).
module am29338_full_empty_detector (
    input  wire [5:0] QPTR,
    input  wire [5:0] DPTR,
    output wire       SLICE_FULL,
    output wire       SLICE_EMPTY
);
    assign SLICE_EMPTY = QPTR == DPTR;
    assign SLICE_FULL  = QPTR == (DPTR ^ 6'b100000);
endmodule
