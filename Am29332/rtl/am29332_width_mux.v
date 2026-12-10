`default_nettype none
// Width mux: the W pins or the status register's width field (STATUS<12:8>).
module am29332_width_mux (
    input  wire       SEL_REG,
    input  wire [4:0] W,
    input  wire [4:0] WR,
    output wire [4:0] WIDTH
);
    assign WIDTH = SEL_REG ? WR : W;
endmodule
