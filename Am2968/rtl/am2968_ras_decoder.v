`default_nettype none
// Am2968 RAS decoder (RAS Output Function Table): with RASI HIGH, all four
// RAS LOW in the refresh and clear modes, and in Read/Write (CS LOW) the one
// picked by the bank latch. All HIGH while RASI is LOW.
module am2968_ras_decoder (
    input  wire       RASI,
    input  wire       CS_n,
    input  wire [1:0] MC,
    input  wire [1:0] BANK,
    output wire [3:0] RAS_n
);
    wire rw = MC == 2'b10;
    assign RAS_n = !RASI ? 4'hF : !rw ? 4'h0 : CS_n ? 4'hF : ~(4'd1 << BANK);
endmodule
