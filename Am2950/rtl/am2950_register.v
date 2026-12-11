`default_nettype none
// Am2950/2951/2952/2953 R or S register: eight D flip-flops loaded on CP's
// rising edge while CE is LOW.
module am2950_register (
    input  wire       CP,
    input  wire       CE_n,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CP) if (!CE_n) Q <= D;
endmodule
