`default_nettype none
// Am29338 memory slice (Figure 2): 32 x 9 RAM, queue and dequeue pointers
// with their adders, and the full/empty detector. The dequeue pointer
// starts at POS rows (horizontal cascading) after RESET or RXMIT.
module am29338_memory_slice (
    input  wire       QCLK,
    input  wire       QEN_n,
    input  wire       DQCLK,
    input  wire       DQEN_n,
    input  wire       RESET_n,
    input  wire       RXMIT_n,
    input  wire [1:0] POS,
    input  wire       QUEUE_ADJ,    // this slice takes a byte this cycle
    input  wire [2:0] DEQUEUE_ADJ,
    input  wire [8:0] D,
    output wire [8:0] Q,
    output wire       SLICE_FULL,
    output wire       SLICE_EMPTY
);
    wire [5:0] qptr, dptr;

    am29338_pointer u_qptr (.CLK(QCLK), .EN_n(QEN_n), .CLR_n(RESET_n), .INIT(6'd0),
                            .ADJ({2'b00, QUEUE_ADJ}), .PTR(qptr));
    am29338_pointer u_dptr (.CLK(DQCLK), .EN_n(DQEN_n), .CLR_n(RESET_n && RXMIT_n),
                            .INIT({4'b0000, POS}), .ADJ(DEQUEUE_ADJ), .PTR(dptr));

    am29338_slice_ram u_ram (.WE(!QCLK && !QEN_n && QUEUE_ADJ && RESET_n), .WADDR(qptr[4:0]),
                             .D(D), .RADDR(dptr[4:0]), .Q(Q));

    am29338_full_empty_detector u_fed (.QPTR(qptr), .DPTR(dptr),
                                       .SLICE_FULL(SLICE_FULL), .SLICE_EMPTY(SLICE_EMPTY));
endmodule
