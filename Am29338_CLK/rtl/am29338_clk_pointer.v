`default_nettype none
// Am29338_CLK queue or dequeue pointer with its increment/add: a 6-bit row
// pointer that loads INIT on the rising CLK edge while CLR_n is LOW, else
// adds ADJ while EN is LOW.
module am29338_clk_pointer (
    input  wire       CLK,
    input  wire       EN_n,
    input  wire       CLR_n,
    input  wire [5:0] INIT,
    input  wire [2:0] ADJ,
    output reg  [5:0] PTR
);
    always @(posedge CLK)
        if (!CLR_n)
            PTR <= INIT;
        else if (!EN_n)
            PTR <= PTR + {3'b000, ADJ};
endmodule
