`default_nettype none
// Am2930 B multiplexer: D, R or zero.
module am2930_b_mux (
    input  wire       B_D,
    input  wire       B_R,
    input  wire [3:0] D,
    input  wire [3:0] R,
    output wire [3:0] B
);
    assign B = B_D ? D : (B_R ? R : 4'h0);
endmodule
