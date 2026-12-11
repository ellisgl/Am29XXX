`default_nettype none
// Am2954/2955 register: eight D flip-flops loaded on CP's rising edge.
module am2954_register (
    input  wire       CP,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CP) Q <= D;
endmodule
