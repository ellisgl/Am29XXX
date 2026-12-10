`default_nettype none
// Am2909 4 x 4 file (the stack). STK0 is the word at the stack pointer; a
// push writes uPC at the next word.
module am2909_file (
    input  wire       CP,
    input  wire       WE,
    input  wire [1:0] WADDR,
    input  wire [3:0] DIN,
    input  wire [1:0] RADDR,
    output wire [3:0] DOUT
);
    reg [3:0] mem [0:3];
    assign DOUT = mem[RADDR];
    always @(posedge CP)
        if (WE)
            mem[WADDR] <= DIN;
endmodule
