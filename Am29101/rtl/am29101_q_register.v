`default_nettype none
// Am29C101 Q register: loads on the rising edge of CP.
module am29101_q_register (
    input  wire        CP,
    input  wire [15:0] D,
    output reg  [15:0] Q
);
    always @(posedge CP)
        Q <= D;
endmodule
