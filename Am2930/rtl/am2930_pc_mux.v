`default_nettype none
// Am2930 PC multiplexer: the incrementer takes the adder output (jumps) or PC.
module am2930_pc_mux (
    input  wire       TO_PC,
    input  wire [3:0] SUM,
    input  wire [3:0] PC,
    output wire [3:0] X
);
    assign X = TO_PC ? SUM : PC;
endmodule
