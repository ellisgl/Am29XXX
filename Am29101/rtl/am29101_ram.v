`default_nettype none
// Am29C101 16-word x 16-bit two-port register stack.
//
// The original writes the RAM while CP is LOW and holds the A and B port
// outputs in latches that close while CP is LOW. Here every state change is
// on the rising edge of CP and reads are combinational, so a read-modify-
// write of one word in a single cycle sees the old value, as on the chip
// (same reading as ../Am2901, docs/datasheet-notes.md).
module am29101_ram (
    input  wire        CP,
    input  wire        WE,
    input  wire [3:0]  A,
    input  wire [3:0]  B,
    input  wire [15:0] DIN,
    output wire [15:0] AOUT,
    output wire [15:0] BOUT
);
    reg [15:0] mem [0:15];

    assign AOUT = mem[A];
    assign BOUT = mem[B];

    always @(posedge CP)
        if (WE)
            mem[B] <= DIN;
endmodule
