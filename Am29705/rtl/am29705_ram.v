`default_nettype none
// Am29705 16-word by 4-bit two-port RAM, with its A and B address decoders.
// Writes are level sensitive: while both write enables are LOW, the word at
// the B address follows D. Each port reads the word at its address, so a
// word being written reads as the data being written. Written as
// always_latch: read this file as SystemVerilog.
module am29705_ram (
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       WE1_n,
    input  wire       WE2_n,
    input  wire [3:0] D,
    output wire [3:0] QA,
    output wire [3:0] QB
);
    reg [3:0] mem [0:15];
    wire we = !WE1_n && !WE2_n;

    genvar w;
    generate
        for (w = 0; w < 16; w = w + 1) begin : g_word
            wire sel = we && B == w;
            always_latch
                if (sel) mem[w] = D;
        end
    endgenerate

    assign QA = mem[A];
    assign QB = mem[B];
endmodule
