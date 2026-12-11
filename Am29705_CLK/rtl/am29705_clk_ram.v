`default_nettype none
// Am29705_CLK 16-word by 4-bit two-port RAM, written on the rising CLK edge
// while WE1 and WE2 are LOW. QA and QB are the words at the A and B addresses
// as they will be after the edge (write-through, as the chip reads the data
// being written).
module am29705_clk_ram (
    input  wire       CLK,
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
    always @(posedge CLK)
        if (we) mem[B] <= D;
    assign QA = (we && A == B) ? D : mem[A];
    assign QB = we ? D : mem[B];
endmodule
