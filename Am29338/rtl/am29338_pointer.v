`default_nettype none
// Am29338 queue or dequeue pointer with its increment/add (Figure 2): a
// 6-bit row pointer (5 RAM address bits and a wrap bit) that adds ADJ on the
// rising CLK edge while EN is LOW, and is INIT while CLR_n is LOW (a level,
// as RESET and RXMIT act on the chip).
//
// Built as a counter cleared to 0 while CLR_n is LOW plus an offset latch
// that follows INIT while CLR_n is LOW: PTR = count + offset. This is the
// same as loading INIT, and it maps to ordinary async-clear flip-flops (a
// flip-flop that loads a variable value asynchronously does not). Written
// with always_latch: read this file as SystemVerilog.
module am29338_pointer (
    input  wire       CLK,
    input  wire       EN_n,
    input  wire       CLR_n,
    input  wire [5:0] INIT,
    input  wire [2:0] ADJ,
    output wire [5:0] PTR
);
    reg [5:0] count, offset;

    always @(posedge CLK or negedge CLR_n)
        if (!CLR_n)
            count <= 6'd0;
        else if (!EN_n)
            count <= count + {3'b000, ADJ};

    always_latch
        if (!CLR_n)
            offset = INIT;

    assign PTR = count + offset;
endmodule
