`default_nettype none
// Comparator: EQUAL is HIGH when comparison is enabled and the interrupt
// mux output equals R; reset forces it LOW.
module am29331_comparator (
    input  wire        RST,
    input  wire        ENABLED,
    input  wire [15:0] ADDR,
    input  wire [15:0] R,
    output wire        EQUAL
);
    assign EQUAL = !RST && ENABLED && ADDR == R;
endmodule
