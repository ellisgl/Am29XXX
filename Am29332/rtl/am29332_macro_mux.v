`default_nettype none
// Macro/micro mux: M/m HIGH takes carry and link from MCin and MLINK
// instead of the status register's C and L.
module am29332_macro_mux (
    input  wire MM,
    input  wire MCIN,
    input  wire MLINK,
    input  wire C,
    input  wire L,
    output wire CIN,
    output wire LIN
);
    assign CIN = MM ? MCIN : C;
    assign LIN = MM ? MLINK : L;
endmodule
