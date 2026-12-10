`default_nettype none
// Am29203 16-word x 4-bit two-port register stack.
//
// The original writes the RAM while CP is LOW and holds the A and B port
// outputs in latches that close while CP is LOW. For the FPGA every state
// change happens on the rising edge of CP and reads are combinational, so a
// read-modify-write of one word in a single cycle sees the old value, as on
// the real chip (docs/datasheet-notes.md, decision 1).
module am29203_ram (
    input  wire       CP,
    input  wire       WE,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire [3:0] DIN,
    output wire [3:0] AOUT,
    output wire [3:0] BOUT
);
    reg [3:0] mem [0:15];

    assign AOUT = mem[A];
    assign BOUT = mem[B];

    always @(posedge CP)
        if (WE)
            mem[B] <= DIN;
endmodule
