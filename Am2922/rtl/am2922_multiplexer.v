`default_nettype none
// Am2922 eight-input multiplexer: AND-OR of D0-D7, decoded by the register's
// select outputs and enabled by ME LOW. Disabled, its output is LOW.
module am2922_multiplexer (
    input  wire [7:0] D,
    input  wire [2:0] SEL,
    input  wire       ME_n,
    output wire       M
);
    assign M = !ME_n && D[SEL];
endmodule
