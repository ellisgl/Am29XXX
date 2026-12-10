`default_nettype none
// Am2964 RAS decoder: one of four RAS outputs, picked by the bank select
// latch, or all four during refresh.
module am2964_ras_decode (
    input  wire [1:0] BANK,
    input  wire       RASI_n,
    input  wire       RFSH_n,
    output wire [3:0] RAS_n
);
    assign RAS_n = !RFSH_n ? {4{RASI_n}} : ~({3'b000, !RASI_n} << BANK);
endmodule
