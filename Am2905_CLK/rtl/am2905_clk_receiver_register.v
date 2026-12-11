`default_nettype none
// Am2905_CLK (and Am2906_CLK, Am2907_CLK) receiver register: the receiver
// latches as flip-flops, loaded from the bus on DRCP's rising edge while RLE is
// LOW. The bus is sampled with the driver register's value before the edge.
module am2905_clk_receiver_register (
    input  wire       DRCP,
    input  wire       RLE_n,
    input  wire [3:0] BUS,
    output reg  [3:0] Q
);
    always @(posedge DRCP)
        if (!RLE_n) Q <= BUS;
endmodule
