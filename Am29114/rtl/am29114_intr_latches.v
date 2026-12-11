`default_nettype none
// Am29114 interrupt latches and input mode mux. Pulse mode (IM LOW): an S-R
// latch per line, set while INT is LOW, reset by its interrupt register bit
// (and by RESET). Level mode (IM HIGH): the latches are transparent, so the
// interrupt register sees the lines themselves.
module am29114_intr_latches (
    input  wire       IM,
    input  wire       RESET,
    input  wire [7:0] INT_n,
    input  wire [7:0] IR,           // interrupt register: clears its latches
    output reg  [7:0] REQ
);
    // Per bit: open (following NOT INT) in level mode, while INT is LOW, or
    // while the bit is being reset; otherwise it holds.
    genvar k;
    for (k = 0; k < 8; k = k + 1) begin : g_lat
        always_latch
            if (IM || RESET || !INT_n[k] || IR[k])
                REQ[k] = !INT_n[k];
    end
endmodule
