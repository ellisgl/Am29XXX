`default_nettype none
// Am2964 address multiplexer: the refresh address during refresh (RFSH LOW),
// otherwise the row (MSEL HIGH) or column address.
module am2964_address_mux (
    input  wire [7:0] ROW,
    input  wire [7:0] COL,
    input  wire [7:0] RADDR,
    input  wire       MSEL,
    input  wire       RFSH_n,
    output wire [7:0] Q
);
    assign Q = !RFSH_n ? RADDR : (MSEL ? ROW : COL);
endmodule
