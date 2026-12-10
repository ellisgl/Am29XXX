`default_nettype none
// Q register: loads on the rising CP edge unless HOLD.
module am29332_q_register (
    input  wire        CP,
    input  wire        HOLD,
    input  wire [31:0] D,
    output reg  [31:0] Q
);
    always @(posedge CP)
        if (!HOLD) Q <= D;
endmodule
