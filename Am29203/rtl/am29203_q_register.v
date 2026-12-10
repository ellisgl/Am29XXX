`default_nettype none
// Am29203 Q register: loads on the rising edge of CP while IEN is LOW.
module am29203_q_register (
    input  wire       CP,
    input  wire       EN,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CP)
        if (EN)
            Q <= D;
endmodule
