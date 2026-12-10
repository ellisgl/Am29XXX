`default_nettype none
// Am2909 microprogram counter register: loads the incrementer output on every
// rising edge of CP.
module am2909_upc (
    input  wire       CP,
    input  wire [3:0] D,
    output reg  [3:0] Q
);
    always @(posedge CP)
        Q <= D;
endmodule
