`default_nettype none
// Am29705 / Am29705A 16-word by 4-bit two-port RAM (1983 data book).
// Fully asynchronous: a level-written RAM and two transparent output latches
// (Am29705_CLK is the clocked part). Active-LOW pins end in _n. YA and YB
// are three-state: the value and its enable.
module am29705 (
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire [3:0] D,
    input  wire       WE1_n,
    input  wire       WE2_n,
    input  wire       LE,
    input  wire       ALO_n,        // force A LOW
    input  wire       OEA_n,
    input  wire       OEB_n,
    output wire [3:0] YA,
    output wire       YA_oe,
    output wire [3:0] YB,
    output wire       YB_oe
);
    wire [3:0] qa, qb;
    am29705_ram u_ram (.A(A), .B(B), .WE1_n(WE1_n), .WE2_n(WE2_n), .D(D), .QA(qa), .QB(qb));
    am29705_a_latch u_la (.LE(LE), .ALO_n(ALO_n), .D(qa), .Q(YA));
    am29705_b_latch u_lb (.LE(LE), .D(qb), .Q(YB));
    assign YA_oe = !OEA_n;
    assign YB_oe = !OEB_n;
endmodule
