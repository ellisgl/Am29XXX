`default_nettype none
// Am2958 octal inverting buffer/line driver/line receiver with three-state
// outputs, 1983 data book: two groups of four, enabled by 1G and 2G. Each
// Y group is split into Y / Y_oe. Combinational: no _CLK part. (The Am2959
// is the same with true outputs.)
module am2958 (
    input  wire       G1_n,
    input  wire       G2_n,
    input  wire [3:0] A1,
    input  wire [3:0] A2,
    output wire [3:0] Y1,
    output wire       Y1_oe,
    output wire [3:0] Y2,
    output wire       Y2_oe
);
    am2958_buffer u_1 (.G_n(G1_n), .A(A1), .Y(Y1), .Y_oe(Y1_oe));
    am2958_buffer u_2 (.G_n(G2_n), .A(A2), .Y(Y2), .Y_oe(Y2_oe));
endmodule
