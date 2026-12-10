`default_nettype none
// Am29C660 bit-in-error decode multiplexer: the slice's own syndrome, or in
// the lower slice of a 64-bit word (ID 10) the CB pins, which carry the
// upper slice's syndrome during correction (Figure 8).
module am29c660_decode_mux (
    input  wire [7:0] S,
    input  wire [7:0] CB,
    input  wire [1:0] ID,
    output wire [7:0] X
);
    assign X = (ID == 2'b10) ? CB : S;
endmodule
