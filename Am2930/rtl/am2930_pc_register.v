`default_nettype none
// Am2930 program counter register: loads the incrementer while IEN is LOW.
module am2930_pc_register (
    input  wire       CP,
    input  wire       EN,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CP)
        if (EN)
            Q <= D;
endmodule
