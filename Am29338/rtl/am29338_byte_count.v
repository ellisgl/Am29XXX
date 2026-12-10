`default_nettype none
// Am29338 bytes-in-queue logic (Figure 1): a queue count register and a
// dequeue count register (7 bits each), advanced by the bytes queued and
// dequeued; CNT is their difference.
module am29338_byte_count (
    input  wire       QCLK,
    input  wire       QEN_n,
    input  wire       DQCLK,
    input  wire       DQEN_n,
    input  wire       RESET_n,
    input  wire       RXMIT_n,
    input  wire [1:0] BQ,
    input  wire [3:0] BDQ,
    output wire [6:0] CNT
);
    reg [6:0] qc, dc;
    wire dclr_n = RESET_n && RXMIT_n;

    always @(posedge QCLK or negedge RESET_n)
        if (!RESET_n)
            qc <= 7'd0;
        else if (!QEN_n)
            qc <= qc + ((BQ == 2'b00) ? 7'd4 : {5'b00000, BQ});

    always @(posedge DQCLK or negedge dclr_n)
        if (!dclr_n)
            dc <= 7'd0;
        else if (!DQEN_n)
            dc <= dc + ((BDQ == 4'h0) ? 7'd16 : {3'b000, BDQ});

    assign CNT = qc - dc;
endmodule
