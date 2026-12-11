`default_nettype none
// Am29705_CLK: the Am29705 16-word by 4-bit two-port RAM on one clock, for
// FPGA use. The RAM writes on the rising CLK edge, and the output latches are
// registers loaded on the same edge. One CLK cycle matches one settled state
// of the Am29705: the registers show after the edge what the latches show in
// that state. Active-LOW pins end in _n.
module am29705_clk (
    input  wire       CLK,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire [3:0] D,
    input  wire       WE1_n,
    input  wire       WE2_n,
    input  wire       LE,
    input  wire       ALO_n,
    input  wire       OEA_n,
    input  wire       OEB_n,
    output wire [3:0] YA,
    output wire       YA_oe,
    output wire [3:0] YB,
    output wire       YB_oe
);
    wire [3:0] qa, qb;
    am29705_clk_ram u_ram (.CLK(CLK), .A(A), .B(B), .WE1_n(WE1_n), .WE2_n(WE2_n), .D(D),
                           .QA(qa), .QB(qb));
    am29705_clk_register u_la (.CLK(CLK), .LE(LE), .CLR(!ALO_n), .D(qa), .Q(YA));
    am29705_clk_register u_lb (.CLK(CLK), .LE(LE), .CLR(1'b0), .D(qb), .Q(YB));
    assign YA_oe = !OEA_n;
    assign YB_oe = !OEB_n;
endmodule
