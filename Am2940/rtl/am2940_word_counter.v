`default_nettype none
// Am2940 word counter with its input multiplexer. Loads D or the word count
// register, except in mode 1 where it loads 00 and counts up to the word
// count register. Counts while WCI is LOW: down in mode 0, up in modes 1 and
// 3, never in mode 2. WCO is LOW when WCI is LOW and the counter is at its
// terminal count (00 in mode 0, FF in modes 1 and 3, never in mode 2).
module am2940_word_counter (
    input  wire       CP,
    input  wire       LD_D,        // load D (LOAD WORD COUNT)
    input  wire       LD_WCR,      // load the word count register (REINITIALIZE)
    input  wire       CNT,
    input  wire [1:0] MODE,
    input  wire [7:0] D,
    input  wire [7:0] WCR,
    input  wire       WCI_n,
    output reg  [7:0] WC,
    output wire       WCO_n
);
    wire term = (MODE == 2'd0) ? (WC == 8'h00) :
                (MODE == 2'd2) ? 1'b0 : (WC == 8'hFF);
    assign WCO_n = !(!WCI_n && term);

    always @(posedge CP)
        if (LD_D)
            WC <= (MODE == 2'd1) ? 8'h00 : D;
        else if (LD_WCR)
            WC <= (MODE == 2'd1) ? 8'h00 : WCR;
        else if (CNT && !WCI_n && MODE != 2'd2)
            WC <= (MODE == 2'd0) ? WC - 8'd1 : WC + 8'd1;
endmodule
