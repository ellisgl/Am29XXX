`default_nettype none
// 32-word x 16-bit RAM (register file).
//
// The original part writes the RAM while CP is LOW and has output latches.
// For the FPGA every state change happens on the rising edge of CP; reads are
// combinational, so a read-modify-write of one address in a single cycle sees
// the old value, as on the real chip.
//
// BYTE = 1 (byte mode): only bits [7:0] are written; [15:8] keep their value.
module am29116_ram (
    input  wire        CP,
    input  wire        WE,
    input  wire        BYTE,
    input  wire [4:0]  ADDR,
    input  wire [15:0] Din,
    output wire [15:0] Dout
);
    reg [15:0] mem [0:31];

    assign Dout = mem[ADDR];

    always @(posedge CP) begin
        if (WE) begin
            mem[ADDR][7:0] <= Din[7:0];
            if (!BYTE)
                mem[ADDR][15:8] <= Din[15:8];
        end
    end
endmodule
