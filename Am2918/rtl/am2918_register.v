`default_nettype none
// Am2918 register: four D flip-flops loaded on CP's rising edge.
module am2918_register (
    input  wire       CP,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CP) Q <= D;
endmodule
