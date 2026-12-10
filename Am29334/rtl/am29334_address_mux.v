`default_nettype none
// Am29334 address multiplexer (one per side): the read address while WEC is
// HIGH, the write address while it is LOW. The RAM has one address per side,
// so a side reads the word it is writing.
module am29334_address_mux (
    input  wire       WEC_n,
    input  wire [5:0] AR,
    input  wire [5:0] AW,
    output wire [5:0] ADDR
);
    assign ADDR = WEC_n ? AR : AW;
endmodule
