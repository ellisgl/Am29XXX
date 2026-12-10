`default_nettype none
// Am29338_CLK memory slice RAM, 32 x 9: written on the rising CLK edge while
// WE is HIGH, read asynchronously.
module am29338_clk_slice_ram (
    input  wire       CLK,
    input  wire       WE,
    input  wire [4:0] WADDR,
    input  wire [8:0] D,
    input  wire [4:0] RADDR,
    output wire [8:0] Q
);
    reg [8:0] mem [0:31];

    always @(posedge CLK)
        if (WE)
            mem[WADDR] <= D;

    assign Q = mem[RADDR];
endmodule
