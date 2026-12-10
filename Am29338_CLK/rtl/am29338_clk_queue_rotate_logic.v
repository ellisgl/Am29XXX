`default_nettype none
// Am29338_CLK queue rotate/swap/enable logic: as ../Am29338, on one clock. A modulo-4 counter
// holds the slice that takes the next queued byte. From it and BQ (Table 1)
// it enables the slices that take a byte this cycle, and drives the input
// byte rotator: queued byte i (input lane i XOR BSW) goes to slice
// (counter + i) mod 4. The counter advances on the rising CLK edge while
// QEN is LOW, and clears on the edge while RESET is LOW.
module am29338_clk_queue_rotate_logic (
    input  wire       CLK,
    input  wire       QEN_n,
    input  wire       RESET_n,
    input  wire [1:0] BQ,
    input  wire [1:0] BSW,
    output wire [3:0] SLICE_EN,     // slice s takes a byte
    output wire [3:0] BYTE_EN,      // input lane j is queued (parity check)
    output wire [1:0] ROT,
    output wire [1:0] SWAP
);
    reg [1:0] r;
    wire [2:0] n = (BQ == 2'b00) ? 3'd4 : {1'b0, BQ};

    always @(posedge CLK)
        if (!RESET_n)
            r <= 2'd0;
        else if (!QEN_n)
            r <= r + n[1:0];

    genvar s;
    generate
        for (s = 0; s < 4; s = s + 1) begin : g_slice
            wire [1:0] i = s[1:0] - r;              // queued byte index for slice s
            assign SLICE_EN[s] = {1'b0, i} < n;
            wire [1:0] j = s[1:0] ^ BSW;            // queued byte index of lane s
            assign BYTE_EN[s] = {1'b0, j} < n;
        end
    endgenerate

    assign ROT  = r;
    assign SWAP = BSW;
endmodule
