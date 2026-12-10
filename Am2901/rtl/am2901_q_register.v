`default_nettype none
// Am2901 Q register: loads on the rising edge of CP.
module am2901_q_register (
    input  wire        CP,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CP)
        Q <= D;
endmodule
