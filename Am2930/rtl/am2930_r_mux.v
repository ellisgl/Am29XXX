`default_nettype none
// Am2930 auxiliary register input multiplexer: D, PC, or the adder (R + D + Cn).
module am2930_r_mux (
    input  wire [1:0] R_SEL,       // 0 D, 1 PC, 2 adder
    input  wire [3:0] D,
    input  wire [3:0] PC,
    input  wire [3:0] SUM,
    output wire [3:0] RIN
);
    assign RIN = (R_SEL == 2'd1) ? PC : (R_SEL == 2'd2) ? SUM : D;
endmodule
