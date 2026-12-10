`default_nettype none
// Am29338_CLK dequeue rotate logic: as ../Am29338, on one clock. A modulo-4 counter holds the
// slice with the next byte to dequeue; it sets the output byte rotator and,
// with BDQ (Table 2, 0000 = 16), how far each slice's dequeue pointer moves.
// It advances on the rising CLK edge while DQEN is LOW and clears on the edge while
// RESET or RXMIT is LOW.
module am29338_clk_dequeue_rotate_logic (
    input  wire        CLK,
    input  wire        DQEN_n,
    input  wire        RESET_n,
    input  wire        RXMIT_n,
    input  wire [3:0]  BDQ,
    output wire [11:0] ADJ,         // slice s: rows to advance, ADJ[3*s +: 3]
    output wire [1:0]  ROT          // output rotator: -counter
);
    reg [1:0] r;
    wire [4:0] m = (BDQ == 4'h0) ? 5'd16 : {1'b0, BDQ};
    wire clr_n = RESET_n && RXMIT_n;

    always @(posedge CLK)
        if (!clr_n)
            r <= 2'd0;
        else if (!DQEN_n)
            r <= r + m[1:0];

    // Slice s holds dequeued bytes k = (s - r) mod 4, k + 4, ...: it moves
    // by the number of those below m.
    genvar s;
    generate
        for (s = 0; s < 4; s = s + 1) begin : g_slice
            wire [1:0] k  = s[1:0] - r;
            /* verilator lint_off UNUSEDSIGNAL */
            wire [4:0] up = m + 5'd3 - {3'b000, k};     // ceil((m - k) / 4) = up[4:2]
            /* verilator lint_on UNUSEDSIGNAL */
            assign ADJ[3*s +: 3] = ({3'b000, k} < m) ? up[4:2] : 3'd0;
        end
    endgenerate

    assign ROT = 2'd0 - r;
endmodule
